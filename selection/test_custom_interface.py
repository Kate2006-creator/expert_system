from urllib.parse import parse_qs, urlsplit

from django.test import TestCase
from django.urls import reverse
from . import tests as original
from .models import Consultation
from .schema import active_questions


class CustomInterfaceTests(TestCase):
    setUp = original.WebTests.setUp
    complete = original.WebTests.complete

    def test_home_preserves_user_wording_and_simplified_header(self):
        page = self.client.get('/')
        self.assertContains(page, 'Подбор легкового авто по характеристикам пользователя')
        self.assertContains(page, '<button class="button primary">Начать</button>', html=True)
        self.assertContains(page, 'Экспертная система')
        for removed in ('<footer', 'class="header-label"', 'class="version"', 'class="feature-grid"', 'ВАШИ ЗАДАЧИ. ПОНЯТНЫЙ ВЫБОР.'):
            self.assertNotContains(page, removed)

    def test_question_uses_plain_layout_without_hints(self):
        self.client.post(reverse('selection:start'))
        page = self.client.get(reverse('selection:question', args=[1]))
        self.assertNotContains(page, 'Выберите наиболее подходящий вариант.')
        self.assertNotContains(page, 'Вы можете переместиться и поменять ответ на вопрос.')
        self.assertContains(page, '<title>Экспертная система</title>', html=True)
        self.assertNotContains(page, 'ПОДБИРАЕМ ПОД ВАШИ ЗАДАЧИ')
        self.assertNotContains(page, '<footer')

    def test_new_question_works_in_user_layout(self):
        self.client.post(reverse('selection:start'))
        page = self.client.get(reverse('selection:question', args=[1]))
        self.assertContains(page, 'По каким дорогам вы будете ездить?')
        self.assertContains(page, 'Укатанная грунтовка или гравий')
        response = self.client.post(reverse('selection:question', args=[1]), {'value': ['city', 'gravel']})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['answers']['q_routes'], ['city', 'gravel'])
        page = self.client.get(response.url)
        self.assertContains(page, 'Где будет проходить большая часть поездок?')
        self.assertNotContains(page, 'Трасса')
        response = self.client.post(response.url, {'value': 'city'})
        self.assertContains(self.client.get(response.url), 'Планируете часто ездить на дальние расстояния?')

    def test_multiple_results_keep_user_heading_and_rating(self):
        response, client = self.complete()
        page = client.get(response.url)
        self.assertContains(page, 'Есть несколько направлений для выбора')
        self.assertContains(page, 'Доля рекомендации', count=3)
        self.assertContains(page, 'Сработавшие правила')
        self.assertContains(page, '<title>Результат — Экспертная система</title>', html=True)
        self.assertNotContains(page, '<footer')
        self.assertEqual(Consultation.objects.get().result['schema_version'], 7)

    def test_single_result_uses_singular_heading(self):
        response, client = self.complete({'q_routes': ['offroad'], 'q_offroad': 'required'})
        page = client.get(response.url)
        self.assertEqual(len(Consultation.objects.get().result['bodies']), 1)
        self.assertContains(page, 'Направление для выбора')
        self.assertNotContains(page, 'Есть несколько направлений для выбора')

    def test_transmission_question_uses_short_label(self):
        session = self.client.session
        session['answers'] = original.BASE.copy()
        session.save()
        step = next(i for i, q in enumerate(active_questions(original.BASE), 1) if q['id'] == 'q_transmission')
        page = self.client.get(reverse('selection:question', args=[step]))
        self.assertContains(page, 'Автомат')
        self.assertNotContains(page, 'Без ручного переключения')

    def test_drom_links_follow_each_body_and_only_requested_filters(self):
        ranges = [
            ('1', '3', '3', '/all/', {'maxprice': ['1600000']}),
            ('2', '1', '1', '/new/', {'minprice': ['1600001'], 'maxprice': ['4000000'], 'transmission[]': ['1']}),
            ('3', '2', '2', '/used/', {'minprice': ['4000001'], 'transmission[]': ['2', '3', '4']}),
        ]
        for segment, transmission, condition, path, filters in ranges:
            with self.subTest(condition=condition):
                response, client = self.complete({
                    'q_price_segment': segment, 'q_transmission': transmission, 'q_condition': condition,
                })
                page = client.get(response.url)
                by_key = {body['key']: body for body in page.context['bodies']}
                self.assertContains(page, 'Посмотреть на Дроме', count=len(by_key))
                frame_types = {
                    'Sedan': ['10'], 'Hatchback': ['5', '4'], 'Crossover': ['7'], 'SUV': ['7', '8'],
                    'Pickup': ['12'], 'Minivan': ['6'], 'Station Wagon': ['3'], 'Liftback': ['9'],
                }
                for key, body in by_key.items():
                    link = urlsplit(body['drom_url'])
                    self.assertEqual((link.scheme, link.netloc, link.path), ('https', 'auto.drom.ru', path))
                    self.assertEqual(parse_qs(link.query), {'frametype[]': frame_types[key], **filters})
