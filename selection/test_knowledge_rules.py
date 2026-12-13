import clips
from django.conf import settings
from django.test import SimpleTestCase

from .engine import run_consultation
from .tests import BASE, car


class KnowledgeRuleTests(SimpleTestCase):
    def test_at_least_forty_domain_rules(self):
        environment = clips.Environment()
        environment.load(str(settings.BASE_DIR / 'expert/k.clp'))
        names = {rule.name for rule in environment.rules()}
        domain_rules = {
            name for name in names
            if name.startswith(('type_', 'restrict_', 'filter_', 'check_')) and name != 'type_routes'
        }
        self.assertGreaterEqual(len(domain_rules), 40)

    def test_context_rules_change_the_criterion_for_the_expected_body(self):
        bulky = {'q_cargo': 'bulky', 'n_cargo_seats': '2'}
        long_items = {'q_cargo': 'long', 'n_cargo_seats': '2'}
        compact = {'q_size': 'compact'}
        travel = {'q_long_trips': 'yes'}
        gravel = {'q_routes': ['gravel']}
        group = {'n_seats': '7'}
        scenarios = [
            ('compact_city_hatchback', 'Hatchback', 'size', 16, compact | {'q_routes': ['city']}),
            ('compact_loading_hatchback', 'Hatchback', 'size', 18, compact | bulky),
            ('compact_loading_liftback', 'Liftback', 'size', 8, compact | bulky),
            ('compact_mixed_crossover', 'Crossover', 'size', 9, compact | gravel),
            ('compact_city_sedan', 'Sedan', 'size', 7, compact),
            ('travel_highway_sedan', 'Sedan', 'travel', 9, travel | {'q_routes': ['highway']}),
            ('travel_long_cargo_wagon', 'Station Wagon', 'travel', 12, travel | long_items),
            ('travel_bulky_liftback', 'Liftback', 'travel', 11, travel | bulky),
            ('travel_family_minivan', 'Minivan', 'travel', 14, travel | group),
            ('travel_uneven_crossover', 'Crossover', 'travel', 9, travel | gravel),
            ('cargo_third_row_minivan', 'Minivan', 'cargo', 31, bulky | group | {'n_cargo_seats': '7'}),
            ('cargo_passengers_wagon', 'Station Wagon', 'cargo', 20, bulky | {'n_cargo_seats': '3'}),
            ('cargo_uneven_crossover', 'Crossover', 'cargo', 16, bulky | gravel | {'n_cargo_seats': '3'}),
            ('access_third_row_minivan', 'Minivan', 'passengers', 30, group | {'q_access': 'yes'}),
            ('access_uneven_crossover', 'Crossover', 'passengers', 11, gravel | {'q_access': 'yes'}),
        ]
        for rule, body, criterion, points, answers in scenarios:
            with self.subTest(rule=rule):
                result = run_consultation(BASE | answers, [])
                body_result = next(item for item in result['bodies'] if item['key'] == body)
                self.assertEqual(body_result['breakdown'][criterion], points)
                self.assertIn(f'type_{rule}', {r['rule'] for r in body_result['rules'] if r['selected']})

    def test_optional_offroad_changes_catalog_status(self):
        answers = BASE | {'q_routes': ['city', 'offroad'], 'q_main_route': 'city'}
        before = run_consultation(answers | {'q_offroad': 'avoid'}, [car()])['offers'][0]
        after = run_consultation(answers | {'q_offroad': 'preferred'}, [car()])['offers'][0]
        self.assertEqual(before['status'], 'confirmed')
        self.assertEqual(after['status'], 'provisional')
        self.assertIn('check_preferred_offroad', {item['rule'] for item in after['uncertainties']})

    def test_rear_access_prefers_sliding_doors_without_excluding_other_cars(self):
        answers = BASE | {'q_routes': ['highway'], 'n_seats': '7', 'q_access': 'yes'}
        model = car(body='Minivan', rule_group='model_minivan_budget', seats=7)
        sliding = model | {'code': 'sliding', 'used_price': 1200000, 'rear_sliding_doors': True}
        result = run_consultation(answers, [model, sliding])
        self.assertEqual([offer['car'] for offer in result['offers']], ['sliding', model['code']])
        self.assertEqual([offer['rear-access-match'] for offer in result['offers']], ['yes', 'no'])
        without_preference = run_consultation(answers | {'q_access': 'no'}, [model, sliding])
        self.assertEqual(without_preference['offers'][0]['car'], model['code'])

    def test_cargo_checks_distinguish_platform_and_occupied_third_row(self):
        scenarios = [
            ('check_platform_capacity', {'q_cargo': 'platform'},
             car(body='Pickup', rule_group='model_pickup_budget')),
            ('check_cargo_with_third_row', {'q_cargo': 'bulky', 'n_seats': '7', 'n_cargo_seats': '7'},
             car(body='Minivan', rule_group='model_minivan_budget', seats=7)),
        ]
        for rule, answers, model in scenarios:
            with self.subTest(rule=rule):
                offer = run_consultation(BASE | answers, [model])['offers'][0]
                self.assertEqual({item['rule'] for item in offer['uncertainties']}, {rule})

    def test_catalog_alternative_keeps_mandatory_conditions(self):
        answers = BASE | {'q_routes': ['highway'], 'q_price_segment': '1', 'q_transmission': '2'}
        crossover = car(body='Crossover', rule_group='model_crossover_budget', transmission='AT')
        result = run_consultation(answers, [crossover])
        self.assertTrue(result['catalog_alternative'])
        self.assertEqual([(b['key'], b['share']) for b in result['bodies']], [('Crossover', 100)])
        self.assertTrue(result['offers'])

        result = run_consultation(answers | {'q_cargo': 'platform'}, [crossover])
        self.assertFalse(result['catalog_alternative'])
        self.assertFalse(result['offers'])

    def test_required_rough_road_marks_catalog_offer_as_preliminary(self):
        answers = BASE | {'q_routes': ['city', 'rough'], 'q_main_route': 'rough', 'q_rough': 'preferred'}
        model = car(body='Crossover', rule_group='model_crossover_budget')
        before = run_consultation(answers, [model])['offers'][0]
        after = run_consultation(answers | {'q_rough': 'required'}, [model])['offers'][0]
        self.assertEqual(before['status'], 'confirmed')
        self.assertEqual(after['status'], 'provisional')
        self.assertIn('check_rough_roads_modification', {item['rule'] for item in after['uncertainties']})

    def test_consultation_from_report(self):
        answers = BASE | {
            'q_routes': ['city', 'highway', 'rough'], 'q_main_route': 'mixed', 'q_rough': 'preferred',
            'q_long_trips': 'yes', 'n_seats': '2', 'q_price_segment': '2', 'q_sport': 'yes', 'q_snow': 'yes',
        }
        result = run_consultation(answers)
        self.assertEqual(
            [(body['key'], body['share']) for body in result['bodies']],
            [('Crossover', 35), ('Sedan', 33), ('Liftback', 32)],
        )
        self.assertTrue(all(body['offers'] for body in result['bodies']))
