import logging
from collections import Counter
from urllib.parse import urlencode
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .engine import SCHEMA_VERSION, run_consultation
from .models import BODY_SLUGS, Car, Consultation
from .schema import active_questions, answer_label, clean_value, question_form, validated_answer

logger = logging.getLogger(__name__)

DROM_BODY_TYPES = {
    'Sedan': (10,),
    'Hatchback': (5, 4),
    'Crossover': (7,),
    'SUV': (7, 8),
    'Pickup': (12,),
    'Minivan': (6,),
    'Station Wagon': (3,),
    'Liftback': (9,),
}
DROM_TRANSMISSIONS = {'1': (1,), '2': (2, 3, 4)}
DROM_CONDITIONS = {'1': 'new', '2': 'used'}
ROAD_LABELS = {
    'city': 'город', 'highway': 'трасса', 'rough': 'разбитый асфальт',
    'gravel': 'грунтовка', 'offroad': 'бездорожье',
}
GRAPH_ANSWER_LABELS = {
    'q_routes': 'Дороги', 'q_main_route': 'Основной маршрут',
    'q_rough': 'Разбитый асфальт', 'q_gravel': 'Грунтовка', 'q_offroad': 'Бездорожье',
    'q_long_trips': 'Дальние поездки', 'n_seats': 'Мест с водителем',
    'q_access': 'Удобная посадка сзади', 'q_cargo': 'Груз',
    'n_cargo_seats': 'Мест при перевозке груза', 'q_size': 'Габариты',
}
PRICE_DISPLAY_STEP = 10_000


def graph_steps(rules, inputs):
    answers = {item['key']: item for item in inputs}
    steps = []
    for rule in rules:
        if rule.get('selected') is False:
            continue
        label = rule.get('criterion_label') or 'Выбор кузова'
        surface = ROAD_LABELS.get(rule.get('surface'))
        evidence = []
        for key in rule.get('parents', []):
            if key not in answers:
                continue
            answer = answers[key]
            if key == 'q_routes' and surface:
                evidence.append(('Участок маршрута', surface))
            else:
                evidence.append((GRAPH_ANSWER_LABELS.get(key, answer['title']), answer['value']))
        steps.append({
            'answers': evidence,
            'label': 'Обязательный участок' if rule.get('required') == 'yes' else label,
            'rule': rule['rule'],
        })
    return steps


def catalog_rule_steps(body, exclusions, fired_rules):
    steps = []
    candidates = body.get('candidate_count')
    if candidates or (body.get('offers') and 'model_candidate' in fired_rules):
        steps.append(('model_candidate', f'Моделей рассмотрено: {candidates}' if candidates else ''))

    rejected = Counter(item['rule'] for item in exclusions if item.get('body') == body['key'])
    steps.extend((rule, f'Вариантов исключено: {count}') for rule, count in rejected.items())

    sliding_doors = sum(offer.get('rear-access-match') == 'yes' for offer in body.get('offers', []))
    if sliding_doors:
        steps.append(('prefer_rear_sliding_doors', f'Со сдвижными дверями: {sliding_doors}'))

    checks = Counter(
        item['rule']
        for offer in body.get('offers', [])
        for item in offer.get('uncertainties', [])
    )
    steps.extend((rule, f'В карточках для уточнения: {count}') for rule, count in checks.items())
    return steps


def archived_shortlist(bodies):
    ranked = sorted(bodies, key=lambda body: (-body.get('score', 0), body['key']))[:3]
    weights = [max(0, round(body.get('score', 0) * 1_000_000)) for body in ranked]
    if not any(weights):
        weights = [1] * len(ranked)
    total = sum(weights)
    shares = [divmod(weight * 100, total) for weight in weights]
    winners = sorted(range(len(shares)), key=lambda index: -shares[index][1])
    remainder = 100 - sum(share for share, _ in shares)
    return [
        body | {'share': share + (index in winners[:remainder])}
        for index, (body, (share, _)) in enumerate(zip(ranked, shares))
    ]


def drom_url(body, transmission, condition, price_segment, max_budget):
    frame_types = DROM_BODY_TYPES.get(body)
    if not frame_types:
        return ''
    params = {'frametype[]': frame_types}
    if transmission in DROM_TRANSMISSIONS:
        params['transmission[]'] = DROM_TRANSMISSIONS[transmission]
    if price_segment:
        if price_segment['min_exclusive']:
            params['minprice'] = price_segment['min_exclusive'] + 1
        if price_segment['max_inclusive'] is not None:
            params['maxprice'] = price_segment['max_inclusive']
    elif max_budget:
        params['maxprice'] = max_budget
    section = DROM_CONDITIONS.get(condition, 'all')
    return f'https://auto.drom.ru/{section}/?' + urlencode(params, doseq=True)


def home(request):
    return render(request, 'selection/home.html')


@require_POST
def start(request):
    request.session['answers'] = {}
    return redirect('selection:question', step=1)


def question(request, step):
    answers = dict(request.session.get('answers', {}))
    questions = active_questions(answers)
    if not 1 <= step <= len(questions):
        return redirect('selection:question', step=1)

    for i, previous in enumerate(questions[:step - 1], 1):
        try:
            validated_answer(previous, answers.get(previous['id']), answers)
        except ValueError:
            return redirect('selection:question', step=i)

    current = questions[step - 1]
    form = question_form(
        current,
        data=request.POST if request.method == 'POST' else None,
        initial=answers.get(current['id']),
        answers=answers,
    )
    error = ''
    if request.method == 'POST' and form.is_valid():
        answers[current['id']] = clean_value(current, form.cleaned_data['value'])
        questions = active_questions(answers)
        valid = {}
        for item in questions:
            key = item['id']
            if key not in answers:
                continue
            try:
                valid[key] = validated_answer(item, answers[key], valid)
            except ValueError:
                continue
        answers = valid
        request.session['answers'] = answers
        if step < len(questions):
            return redirect('selection:question', step=step + 1)

        catalog = (
            {
                'code': car.code, 'body': car.body, 'name': car.name, 'rule_group': car.rule_group,
                'new_price': car.new_price, 'used_price': car.used_price, 'seats': car.seats,
                'transmission': car.transmission, 'model_weight': car.model_weight,
                'generation': car.generation, 'source': car.source, 'price_date': car.price_date,
                'rear_sliding_doors': car.rear_sliding_doors,
            }
            for car in Car.objects.filter(active=True, is_demo=False).exclude(catalog_state=Car.CatalogState.REMOVED)
        )
        try:
            output = run_consultation(answers, catalog)
            if not request.session.session_key:
                request.session.create()
            consultation = Consultation.objects.create(
                session_key=request.session.session_key,
                answers=answers,
                result=output,
                knowledge_version=output['version'],
            )
            return redirect('selection:result', pk=consultation.pk)
        except (ValueError, RuntimeError):
            logger.exception('Expert consultation failed')
            error = 'Не удалось завершить подбор. Проверьте ответы и повторите попытку.'

    return render(request, 'selection/question.html', {
        'form': form,
        'step': step,
        'total': len(questions),
        'progress': round(step / len(questions) * 100),
        'question_title': current['title'],
        'error': error,
        'back': step - 1,
    })


def result(request, pk):
    consultation = get_object_or_404(Consultation, pk=pk, session_key=request.session.session_key or '')
    data = consultation.result
    transmission = str(consultation.answers.get('q_transmission', ''))
    condition = str(consultation.answers.get('q_condition', ''))
    inputs = [
        item | {'value': answer_label('q_transmission', transmission)}
        if item['key'] == 'q_transmission' and transmission else item
        for item in data.get('inputs', [])
    ]
    archived = data.get('schema_version') != SCHEMA_VERSION
    snapshot = data.get('bodies', [])
    if archived:
        snapshot = archived_shortlist(snapshot)
    fired_rules = {event['rule'] for event in data.get('rule_trace', [])}
    offer_codes = {offer.get('car') for body in snapshot for offer in body.get('offers', [])}
    inactive_codes = set(Car.objects.filter(code__in=offer_codes).filter(
        Q(active=False) | Q(catalog_state=Car.CatalogState.REMOVED),
    ).values_list('code', flat=True))
    bodies = []
    for body in snapshot:
        body = body | {'offers': [
            offer | {'display_price': (offer['price'] + PRICE_DISPLAY_STEP // 2) // PRICE_DISPLAY_STEP * PRICE_DISPLAY_STEP}
            for offer in body.get('offers', [])
            if offer.get('car') not in inactive_codes
            and not any(item['rule'] == 'check_demo' for item in offer.get('uncertainties', []))
        ]}
        bodies.append(body | {
            'image_slug': BODY_SLUGS.get(body['key']),
            'drom_url': drom_url(body['key'], transmission, condition, data.get('price_segment'), data.get('max_budget')),
            'steps': graph_steps(body.get('rules', []), inputs),
            'catalog_steps': catalog_rule_steps(body, data.get('excluded', []), fired_rules),
        })
    return render(request, 'selection/result.html', {
        'data': data,
        'archived': archived,
        'bodies': bodies,
        'inputs': inputs,
    })


@require_POST
def edit(request, pk):
    consultation = get_object_or_404(Consultation, pk=pk, session_key=request.session.session_key or '')
    request.session['answers'] = consultation.answers
    return redirect('selection:question', step=1)
