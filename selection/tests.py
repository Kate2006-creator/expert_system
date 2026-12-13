import json
import clips
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import SimpleTestCase,TestCase,Client,override_settings
from django.conf import settings
from django.urls import reverse
from django.core.management import call_command
from django.core.exceptions import ValidationError
from .engine import run_consultation
from .models import Car,Consultation
from .schema import active_questions

BASE = {
    'q_routes': ['city', 'highway'], 'q_main_route': 'city', 'q_long_trips': 'no',
    'n_seats': '3', 'q_access': 'no', 'q_cargo': 'bags', 'q_size': 'none',
    'q_price_segment': '1', 'q_condition': '3',
    'q_transmission': '3', 'q_fuel': 'no', 'q_sport': 'no', 'q_snow': 'no',
}
USER_PROFILE = BASE | {
    'q_routes': ['highway', 'offroad'], 'q_main_route': 'highway', 'q_offroad': 'required',
    'q_long_trips': 'yes', 'n_seats': '5', 'q_price_segment': '2', 'q_condition': '1',
    'q_transmission': '2', 'q_fuel': 'yes', 'q_sport': 'yes',
}


def car(**kwargs):
    return {'code':'test-car','body':'Sedan','name':'Тестовый седан','rule_group':'model_sedan_budget','new_price':1800000,'used_price':1000000,'transmission':'BOTH','model_weight':0.9,'seats':5,'used_age':2,'generation':'Тестовая модификация','source':'Тестовые данные','price_date':'2026-12-01','is_demo':False}|kwargs

class EngineTests(SimpleTestCase):
    def consult(self,changes=None,catalog=None):return run_consultation(BASE|(changes or {}),catalog)
    def test_new_only_does_not_require_age(self):
        p=BASE|{'q_condition':'1','q_price_segment':'2'}
        r=run_consultation(p,[car()]);self.assertEqual(len(r['offers']),1);self.assertEqual(r['offers'][0]['kind'],'new')
    def test_price_segment_boundaries_have_no_gaps_or_overlaps(self):
        prices=[1,1599999,1600000,1600001,3999999,4000000,4000001,15000000]
        catalog=[car(code=f'p-{price}',new_price=price,used_price=None) for price in prices]
        results={}
        for segment in ('1','2','3'):
            r=self.consult({'q_price_segment':segment,'q_condition':'1'},catalog)
            results[segment]={o['price'] for o in r['offers']}
            self.assertTrue(all(x['rule']=='filter_price_segment' for x in r['excluded']))
        self.assertEqual(results['1'],{1,1599999,1600000})
        self.assertEqual(results['2'],{1600001,3999999,4000000})
        self.assertEqual(results['3'],{4000001,15000000})
        self.assertEqual(set.union(*results.values()),set(prices))
        self.assertFalse(results['1'] & results['2'] or results['2'] & results['3'])
    def test_new_and_used_variants_can_belong_to_different_segments(self):
        low=self.consult({'q_price_segment':'1'},[car()])
        mid=self.consult({'q_price_segment':'2'},[car()])
        self.assertEqual([o['kind'] for o in low['offers']],['used'])
        self.assertEqual([o['kind'] for o in mid['offers']],['new'])
    def test_price_segment_does_not_change_body_inference(self):
        results=[self.consult({'q_price_segment':v},[car()]) for v in ('1','2','3')]
        self.assertEqual([b['key'] for b in results[0]['bodies']],[b['key'] for b in results[2]['bodies']])
        self.assertEqual(results[0]['evidence'],results[2]['evidence'])
        self.assertFalse(results[2]['offers'])
    def test_web_and_clips_segment_definitions_agree(self):
        from .schema import PRICE_SEGMENTS
        e=clips.Environment();e.load(str(settings.BASE_DIR/'expert/k.clp'));e.reset()
        bands={str(f['code']):dict(f) for f in e.facts() if f.template.name=='price-segment'}
        for segment in PRICE_SEGMENTS:
            actual=bands[segment['code']]
            self.assertEqual(actual['label'],segment['label'])
            self.assertEqual(actual['range-label'],segment['range_label'])
            self.assertEqual(actual['min-exclusive'],segment['min_exclusive'])
            self.assertEqual(actual['max-inclusive'],segment['max_inclusive'] or -1)
    def test_used_offers_do_not_require_catalog_age(self):
        result = self.consult({'q_condition': '2'}, [car(used_age=None)])
        self.assertEqual([(o['kind'], o['status']) for o in result['offers']], [('used', 'confirmed')])
    def test_automatic_excludes_manual(self):
        r=self.consult({'q_transmission':'2'},[car(transmission='MT')]);self.assertFalse(r['offers'])
    def test_known_insufficient_seats_are_rejected(self):
        p={'n_seats':'7'}
        cars=[car(body='Minivan',rule_group='model_minivan_budget',seats=5)]
        r=self.consult(p,cars);self.assertFalse(r['offers']);self.assertTrue(any(x['rule']=='filter_seats' for x in r['excluded']))
    def test_unknown_seats_never_confirmed(self):
        r=self.consult(catalog=[car(seats=None)]);self.assertEqual(r['offers'][0]['status'],'provisional')
    def test_catalog_group_is_not_used_as_a_fixed_price_segment(self):
        r=self.consult({'q_price_segment':'1'},[car(rule_group='model_sedan_high')]);self.assertTrue(r['offers'])
    def test_top3_sorted_by_score_not_fact_insertion(self):
        r=self.consult(catalog=[car(code='weak',model_weight=0.3),car(code='strong',model_weight=0.95),car(code='medium',model_weight=0.7),car(code='fourth',model_weight=0.5)])
        self.assertEqual([o['car'] for o in r['top_models']],['strong','medium','fourth'])
    def test_new_used_variants_do_not_duplicate_top3(self):
        r=self.consult(catalog=[car()]);self.assertEqual(len(r['top_models']),1);self.assertEqual(r['top_models'][0]['kind'],'used')
    def test_no_catalog_does_not_fall_back_to_bundled_data(self):self.assertFalse(self.consult(catalog=[])['offers'])
    def test_evidence_points_to_actual_answers(self):
        r=self.consult();keys={a['key'] for a in r['inputs']}
        self.assertTrue(all(set(e['parents'])<=keys for e in r['evidence']))
    def test_runs_are_isolated(self):
        a=self.consult();self.consult({'q_routes':['offroad'],'q_offroad':'required'});b=self.consult()
        self.assertEqual(a['bodies'],b['bodies'])
    def test_validation_rejects_missing_invalid_and_code_text(self):
        for change in [{'q_price_segment':'0'},{'q_price_segment':'4'},{'q_price_segment':'1.6'},{'q_routes':['(halt)']},{'q_condition':'8'}]:
            with self.assertRaises(ValueError):self.consult(change)
    def test_legacy_demo_rows_are_not_sent_to_clips(self):
        result = self.consult(catalog=[car(is_demo=True)])
        self.assertFalse(result['offers'])
        self.assertFalse(any(body['candidate_count'] for body in result['bodies']))
class ConsoleRouter(clips.Router):
    def __init__(self,text):super().__init__('test-console',50);self.text=text;self.index=0;self.output=''
    def query(self,name):return name in ('stdin','stdout','stderr','stdwrn')
    def write(self,name,text):self.output+=text
    def read(self,name):
        if self.index>=len(self.text):return -1
        c=ord(self.text[self.index]);self.index+=1;return c
    def unread(self,name,char):self.index-=1;return char

class ConsoleTests(SimpleTestCase):
    def execute(self,text):
        e=clips.Environment();router=ConsoleRouter(text);e.add_router(router)
        e.load(str(settings.BASE_DIR / 'expert/k.clp'))
        e.load(str(settings.BASE_DIR / 'expert/catalog.clp'))
        e.reset()
        self.assertLess(e.run(5000), 5000)
        return e,router.output
    def test_used_car_console_finishes_with_no_age_question(self):
        e,out=self.execute('city highway\nhighway\nno\n3\nno\nbags\nnone\n2\n2\n3\nno\nno\nno\n')
        self.assertTrue(any(f.template.name=='phase' and str(f['value'])=='done' for f in e.facts()))
        self.assertNotIn('Какой возраст подержанного автомобиля допустим?',out)
        self.assertIn('=== ДО ТРЁХ МОДЕЛЕЙ ===',out)
    def test_bad_segment_reprompt_and_eof(self):
        e,out=self.execute('city\nno\n2\nbags\nnone\n-1\n2.5\n2\n')
        self.assertEqual(out.count('Недопустимое значение.'),2);self.assertIn('Консультация прервана.',out)

class WebTests(TestCase):
    def setUp(self):call_command('seed_catalog',stdout=StringIO())
    def complete(self,answers=None,client=None):
        c=client or self.client;p=BASE|(answers or {})
        c.post(reverse('selection:start'))
        response=None
        for i,q in enumerate(active_questions(p),1):response=c.post(reverse('selection:question',args=[i]),{'value':p[q['id']]})
        return response,c
    def test_home(self):self.assertContains(self.client.get('/'),'Подбор легкового авто по характеристикам пользователя')
    def test_wizard_saves_result_and_actual_graph_data(self):
        response,c=self.complete();self.assertEqual(response.status_code,302)
        result=c.get(response.url);self.assertContains(result,'Сработавшие правила');self.assertContains(result,'reason-graph');self.assertEqual(Consultation.objects.count(),1)
    def test_new_only_web_flow(self):
        response,c=self.complete({'q_condition':'1'});self.assertEqual(c.get(response.url).status_code,200)
    def test_other_session_cannot_open_result(self):
        response,_=self.complete();self.assertEqual(Client().get(response.url).status_code,404)
    def test_back_navigation_restores_answer(self):
        self.client.post(reverse('selection:start'));self.client.post(reverse('selection:question',args=[1]),{'value':['city','rough']})
        self.assertContains(self.client.get(reverse('selection:question',args=[1])),'checked')
    def test_cannot_jump_over_questions(self):
        response=self.client.get(reverse('selection:question',args=[8]));self.assertRedirects(response,reverse('selection:question',args=[1]))
    def test_invalid_input_stays_on_same_step(self):
        response=self.client.post(reverse('selection:question',args=[1]),{'value':'99'});self.assertEqual(response.status_code,200);self.assertFalse(Consultation.objects.exists())
    def test_start_is_post_and_csrf_protected(self):
        self.assertEqual(self.client.get(reverse('selection:start')).status_code,405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse('selection:start')).status_code,403)
    def test_repeat_seed_does_not_destroy_edited_records(self):
        obj=Car.objects.first();obj.name='Моя исправленная запись';obj.save();call_command('seed_catalog',stdout=StringIO());obj.refresh_from_db();self.assertEqual(obj.name,'Моя исправленная запись')
    def test_seed_removes_only_file_entries_from_recommendations_and_can_restore_them(self):
        answers = {
            'q_routes': ['city', 'highway', 'gravel'], 'q_main_route': 'mixed',
            'q_price_segment': '2', 'q_transmission': '2',
        }
        response, client = self.complete(answers)
        imported = Car.objects.get(name='Nissan Qashqai', used_price=2049800)
        self.assertContains(client.get(response.url), imported.name)
        manual = Car.objects.create(
            code='drom-987654-used', name='Добавлена вручную', body='Crossover',
            segment='mid', used_price=2050000, transmission='AT', seats=5, is_demo=False,
        )
        with TemporaryDirectory() as directory:
            base = Path(directory)
            expert = base / 'expert'
            expert.mkdir()
            (expert / 'k.clp').write_bytes((settings.BASE_DIR / 'expert/k.clp').read_bytes())
            (expert / 'catalog.clp').write_text('(deffacts verified-catalog)\n', encoding='utf-8')
            with override_settings(BASE_DIR=base):
                call_command('seed_catalog', stdout=StringIO())
        imported.refresh_from_db()
        manual.refresh_from_db()
        self.assertEqual(imported.catalog_state, Car.CatalogState.REMOVED)
        self.assertEqual(manual.catalog_state, Car.CatalogState.MANUAL)
        self.assertNotContains(client.get(response.url), imported.name)
        current, client = self.complete(answers, client=client)
        self.assertNotContains(client.get(current.url), imported.name)
        self.assertContains(client.get(current.url), manual.name)
        call_command('seed_catalog', stdout=StringIO())
        imported.refresh_from_db()
        self.assertEqual(imported.catalog_state, Car.CatalogState.LISTED)
    def test_verified_catalog_entry_requires_sources(self):
        obj=Car.objects.first();obj.source=''
        with self.assertRaises(ValidationError):obj.full_clean()
    def test_seed_catalog_covers_each_body_and_disables_demo_rows(self):
        verified = Car.objects.filter(is_demo=False, active=True)
        self.assertEqual(verified.values('body').distinct().order_by().count(), 8)
        for item in verified:
            self.assertTrue(item.seats and item.generation and item.price_date)
            self.assertEqual(len(item.source.split()), 2)
            self.assertIn(item.transmission, ('AT', 'MT'))
            self.assertNotEqual(bool(item.new_price), bool(item.used_price))
        demo = verified.first()
        demo.pk = None
        demo.code = 'legacy-demo'
        demo.is_demo = True
        demo.save()
        call_command('seed_catalog', stdout=StringIO())
        demo.refresh_from_db()
        self.assertFalse(demo.active)

    def test_real_catalog_can_confirm_rear_access_with_seven_seats(self):
        response, client = self.complete({
            'q_routes': ['highway'], 'n_seats': '7', 'q_access': 'yes',
            'q_price_segment': '1', 'q_condition': '2', 'q_transmission': '2',
        })
        page = client.get(response.url)
        self.assertContains(page, 'Toyota Sienta')
        offers = Consultation.objects.get().result['offers']
        self.assertTrue(offers)
        self.assertTrue(all(offer['status'] == 'confirmed' for offer in offers))
    def test_mixed_route_from_screenshot_finds_models_in_selected_price_range(self):
        response, client = self.complete({
            'q_routes': ['city', 'highway', 'gravel'], 'q_main_route': 'mixed',
            'q_access': 'yes', 'q_price_segment': '2', 'q_transmission': '2',
            'q_fuel': 'yes', 'q_snow': 'yes',
        })
        page = client.get(response.url)
        self.assertContains(page, 'Honda Stepwgn')
        result = Consultation.objects.get().result
        self.assertEqual(sum(body['share'] for body in result['bodies']), 100)
        self.assertTrue(all(body['offers'] for body in result['bodies']))
        self.assertTrue(all(1600000 < offer['price'] <= 4000000 for offer in result['offers']))
    def test_catalog_price_is_rounded_on_result_only(self):
        response, client = self.complete({
            'q_routes': ['city', 'highway', 'gravel'], 'q_main_route': 'mixed',
            'q_access': 'yes', 'q_price_segment': '2', 'q_transmission': '2',
        })
        page = client.get(response.url)
        code = Car.objects.get(name='Nissan Qashqai', used_price=2049800).code
        offers = [offer for body in page.context['bodies'] for offer in body['offers']]
        qashqai = next(offer for offer in offers if offer['car'] == code)
        self.assertEqual((qashqai['price'], qashqai['display_price']), (2049800, 2050000))
        self.assertContains(page, '2 050 000')
        saved = next(o for o in Consultation.objects.get().result['offers'] if o['car'] == code)
        self.assertNotIn('display_price', saved)
        Car.objects.filter(code=code).update(active=False)
        page = client.get(response.url)
        self.assertFalse(any(o['car'] == code for body in page.context['bodies'] for o in body['offers']))
    def test_station_wagon_can_offer_seven_seats(self):
        wagon = car(body='Station Wagon', rule_group='model_wagon_budget', seats=7)
        answers = BASE | {'q_routes': ['highway'], 'n_seats': '7'}
        result = run_consultation(answers, [wagon])
        self.assertEqual([offer['body'] for offer in result['offers']], ['Station Wagon'])

        result = run_consultation(answers | {'n_seats': '8'}, [wagon])
        self.assertFalse(result['offers'])
        self.assertIn('Station Wagon', {item['body'] for item in result['body_restrictions']})
    def test_edit_restores_selected_consultation_snapshot(self):
        response,c=self.complete();consultation=Consultation.objects.get()
        c.post(reverse('selection:start'))
        c.post(reverse('selection:edit',args=[consultation.pk]))
        self.assertEqual(c.session['answers'],consultation.answers)

    def test_saved_v02_result_still_renders_and_can_be_edited(self):
        response,c=self.complete()
        old=Consultation.objects.get()
        old.result.pop('price_segment')
        old.result.update(max_budget=2500000,strict=True)
        old.answers.pop('q_price_segment')
        old.answers.update(n_budget='2500000',q_budget_strict='yes')
        old.save()
        self.assertContains(c.get(response.url),'Архивная консультация')
        c.post(reverse('selection:edit',args=[old.pk]))
        step = next(i for i, q in enumerate(active_questions(old.answers), 1) if q['id'] == 'q_price_segment')
        self.assertEqual(c.get(reverse('selection:question',args=[step])).status_code,200)
        c.post(reverse('selection:question',args=[step]),{'value':'2'})
        self.assertNotIn('n_budget',c.session['answers'])
        self.assertEqual(c.session['answers']['q_price_segment'],'2')
    def test_result_displays_only_the_selected_segment_and_no_strict_question(self):
        response,c=self.complete({'q_price_segment':'1'})
        page=c.get(response.url)
        self.assertContains(page,'До 1,6 млн ₽ включительно')
        self.assertNotContains(page,'Допустимо превышение')
        self.assertNotIn('n_budget',Consultation.objects.get().answers)
        self.assertNotIn('q_budget_strict',Consultation.objects.get().answers)
        self.assertTrue(all(o['price']<=1600000 for o in Consultation.objects.get().result['offers']))
    def test_result_separates_body_evidence_and_catalog_checks(self):
        response,c=self.complete({'q_routes':['highway'], 'n_seats':'1', 'q_condition':'2'})
        page=c.get(response.url)
        self.assertContains(page,'Все ответы')
        self.assertContains(page, '<dt>Участок маршрута</dt><dd>трасса</dd>', html=True)
        self.assertNotContains(page, 'Подходит для поездок по трассе')
        sedan = next(body for body in page.context['bodies'] if body['key'] == 'Sedan')
        self.assertEqual([step['rule'] for step in sedan['steps']], ['type_route_match'])
        self.assertEqual(sedan['share'], 35)
        self.assertEqual(
            {rule for rule, _ in sedan['catalog_steps']},
            {'model_candidate', 'filter_price_segment'},
        )
        self.assertContains(page, 'Как отобраны модели')
        for text in (
            'Полный журнал консультации', 'Как получен результат', 'ОБЪЯСНЕНИЕ РЕКОМЕНДАЦИИ',
            'Проверенные исключения', 'Почему этот вариант?', 'Поколение и модификация не уточнены',
            'Изменить ответы', 'ВАША КОНСУЛЬТАЦИЯ', '3D-просмотр',
        ):
            self.assertNotContains(page, text)
    def test_uncovered_profile_web_is_informative(self):
        response,c=self.complete({'q_routes':['highway','offroad'],'q_main_route':'highway','q_offroad':'required','q_cargo':'platform','n_seats':'7'})
        self.assertContains(c.get(response.url),'Недостаточно оснований для рекомендации')

class RouteRulesTests(SimpleTestCase):
    def test_shortlist_shares_add_to_one_hundred(self):
        scenarios = [(BASE, 3), (BASE | {'q_routes': ['gravel'], 'n_seats': '8'}, 2), (USER_PROFILE, 1)]
        for answers, count in scenarios:
            with self.subTest(count=count):
                result = run_consultation(answers, [])
                bodies = result['bodies']
                self.assertEqual(len(bodies), count)
                self.assertEqual(sum(body['share'] for body in bodies), 100)
                self.assertEqual([body['score'] for body in bodies],
                                 sorted((body['score'] for body in bodies), reverse=True))
        self.assertEqual([b['share'] for b in run_consultation(BASE, [])['bodies']], [34, 33, 33])

    def test_questions_and_options_match_actual_clips(self):
        from .schema import QUESTIONS
        env = clips.Environment()
        env.load(str(settings.BASE_DIR / 'expert/k.clp'))
        env.reset()
        actual = sorted((dict(f) for f in env.facts() if f.template.name == 'question'), key=lambda f: f['order'])
        self.assertEqual(len(QUESTIONS), len(actual))
        for web, clp in zip(QUESTIONS, actual, strict=True):
            self.assertEqual((web['id'], web['kind'], web['text'], web['choices']),
                             (str(clp['id']), str(clp['kind']), clp['text'], list(map(str, clp['choices']))))

    def test_user_route_variants(self):
        profiles = [
            ({}, 'SUV'),
            ({'q_offroad': 'avoid'}, 'Sedan'),
            ({'q_offroad': 'preferred'}, 'Sedan'),
            ({'q_routes': ['highway', 'gravel'], 'q_main_route': 'gravel'}, 'Crossover'),
            ({'q_cargo': 'platform'}, 'Pickup'),
        ]
        for change, expected in profiles:
            with self.subTest(change=change):
                result = run_consultation(USER_PROFILE | change, [])
                self.assertEqual(result['bodies'][0]['key'], expected)
                if expected == 'SUV':
                    self.assertEqual([body['key'] for body in result['bodies']], ['SUV'])
                    grounds = result['bodies'][0]['rules']
                    self.assertTrue(any(r['criterion_label'] == 'Обязательный участок' for r in grounds))
                    self.assertTrue(any(r['rule'] == 'type_long_trip' for r in grounds))

    def test_all_body_types_can_be_first(self):
        profiles = [
            ({'q_routes': ['highway']}, 'Sedan'),
            ({'q_routes': ['city'], 'q_size': 'compact'}, 'Hatchback'),
            ({'q_routes': ['city', 'highway'], 'q_main_route': 'highway',
              'q_cargo': 'bulky', 'n_cargo_seats': '2'}, 'Liftback'),
            ({'q_routes': ['highway'], 'q_cargo': 'long', 'n_cargo_seats': '2'}, 'Station Wagon'),
            ({'q_routes': ['highway'], 'n_seats': '7', 'q_access': 'yes'}, 'Minivan'),
            ({'q_routes': ['highway', 'gravel'], 'q_main_route': 'gravel'}, 'Crossover'),
            ({'q_routes': ['city', 'offroad'], 'q_offroad': 'required'}, 'SUV'),
            ({'q_routes': ['offroad'], 'q_offroad': 'required', 'q_cargo': 'platform'}, 'Pickup'),
        ]
        for change, expected in profiles:
            with self.subTest(body=expected):
                result = run_consultation(BASE | change, [])
                self.assertEqual(result['bodies'][0]['key'], expected)

    def test_mixed_routes_contribute_without_stacking_duplicate_bonuses(self):
        result = run_consultation(USER_PROFILE, [])
        body = result['bodies'][0]
        self.assertEqual(body['breakdown']['travel'], 6.0)
        route_rules = [rule for rule in body['rules'] if rule['criterion'] == 'route']
        self.assertEqual(len(route_rules), 2)
        expected = 100 * sum(rule['weight'] * rule['priority'] for rule in route_rules) / sum(rule['priority'] for rule in route_rules)
        self.assertAlmostEqual(body['breakdown']['route'], expected, delta=0.1)
        self.assertTrue(all(set(e['parents']) <= {a['key'] for a in result['inputs']} for e in result['evidence']))
        self.assertEqual(len(result['rule_trace']), result['fired'])

    def test_cargo_and_gravel_are_preliminary(self):
        answers = BASE | {
            'q_routes': ['highway', 'gravel'], 'q_main_route': 'highway',
            'q_cargo': 'long', 'n_cargo_seats': '2',
        }
        result = run_consultation(answers, [car(body='Station Wagon', rule_group='model_wagon_budget')])
        offer = result['offers'][0]
        self.assertEqual(offer['status'], 'provisional')
        gravel = [rule for rule in result['evidence'] if rule['surface'] == 'gravel']
        self.assertTrue(gravel)
        self.assertTrue(all(rule['required'] == 'no' and rule['priority'] == 1 for rule in gravel))
        self.assertLessEqual({'check_gravel_modification', 'check_cargo_space'},
                             {item['rule'] for item in offer['uncertainties']})

    def test_incompatible_seats_and_platform(self):
        result = run_consultation(USER_PROFILE | {'n_seats': '7', 'q_cargo': 'platform'}, [])
        self.assertFalse(result['bodies'])
        self.assertEqual(result['diagnostics'][0]['code'], 'unsupported_profile')

    def test_validation_of_new_answers(self):
        for change in (
            {'q_routes': []}, {'q_main_route': 'gravel'},
            {'q_routes': ['offroad'], 'q_offroad': 'avoid'},
            {'q_routes': ['city', 'rough']}, {'q_cargo': 'bulky', 'n_cargo_seats': '4'},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                run_consultation(BASE | change, [])

    def test_snow_changes_checks_but_not_body_ranking(self):
        dry = run_consultation(BASE, [car()])
        winter = run_consultation(BASE | {'q_snow': 'yes'}, [car()])
        self.assertEqual(dry['bodies'][0]['points'], winter['bodies'][0]['points'])
        self.assertTrue(any(u['rule'] == 'check_winter_modification'
                            for o in winter['offers'] for u in o['uncertainties']))


class NewQuestionWebTests(TestCase):
    setUp = WebTests.setUp
    complete = WebTests.complete

    def test_mixed_user_profile_is_saved_and_explained(self):
        response, client = self.complete(USER_PROFILE)
        saved = Consultation.objects.get()
        self.assertEqual(saved.result['schema_version'], 7)
        self.assertEqual(saved.answers['q_routes'], ['highway', 'offroad'])
        self.assertEqual(saved.answers['q_offroad'], 'required')
        self.assertEqual(saved.result['bodies'][0]['key'], 'SUV')
        page = client.get(response.url)
        self.assertContains(page, 'Глубокие колеи')
        self.assertContains(page, 'Обязательно проезжать')
        self.assertContains(page, 'Все ответы')
        self.assertNotContains(page, 'Для колей и грязи нужна проходимость')
        self.assertContains(page, '<code>type_route_match</code>', html=True)
        self.assertContains(page, '<code>type_long_trip</code>', html=True)
        offroad = next(step for step in page.context['bodies'][0]['steps']
                       if step['label'] == 'Обязательный участок')
        self.assertIn(('Бездорожье', 'Обязательно проезжать'), offroad['answers'])
        self.assertEqual(offroad['rule'], 'type_route_match')

    def test_size_question_has_two_choices(self):
        session = self.client.session
        session['answers'] = BASE
        session.save()
        questions = active_questions(BASE)
        step = next(i for i, question in enumerate(questions, 1) if question['id'] == 'q_size')
        page = self.client.get(reverse('selection:question', args=[step]))
        for label in ('Какие габариты рассматриваете?', 'Нет ограничений', 'Желательно компактнее'):
            self.assertContains(page, label)
        self.assertNotContains(page, 'гараж')
        self.assertEqual(questions[step]['id'], 'q_price_segment')

    def test_changing_routes_discards_inapplicable_answers(self):
        session = self.client.session
        session['answers'] = USER_PROFILE
        session.save()
        self.client.post(reverse('selection:question', args=[1]), {'value': ['city']})
        answers = self.client.session['answers']
        self.assertEqual(answers['q_routes'], ['city'])
        self.assertNotIn('q_offroad', answers)
        self.assertNotIn('q_main_route', answers)

    def test_legacy_result_renders_without_new_components(self):
        response, client = self.complete()
        saved = Consultation.objects.get()
        saved.result['schema_version'] = 4
        for body in saved.result['bodies']:
            body.pop('breakdown')
            body.pop('points')
        saved.save()
        page = client.get(response.url)
        self.assertContains(page, 'Доля рекомендации')
        self.assertContains(page, 'предыдущей версии')
        self.assertEqual(sum(body['share'] for body in page.context['bodies']), 100)

    def test_empty_database_still_explains_body_and_no_models(self):
        Car.objects.all().delete()
        response, client = self.complete()
        self.assertContains(client.get(response.url), 'В каталоге нет комплектаций под выбранные условия')
        self.assertTrue(Consultation.objects.get().result['bodies'])
