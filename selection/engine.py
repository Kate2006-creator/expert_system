import hashlib
from collections import Counter, defaultdict

import clips
from django.conf import settings

from .models import BODY_LABELS
from .schema import QMAP, answer_label, validate_answers

CRITERIA = {
    'route': ('route-score', 'Маршрут'),
    'passengers': ('passenger-score', 'Пассажиры'),
    'cargo': ('cargo-score', 'Груз'),
    'size': ('size-score', 'Габариты'),
    'travel': ('travel-score', 'Дальние поездки'),
}
SCHEMA_VERSION = 7


def run_consultation(answers, catalog=None):
    answers = validate_answers(answers)
    path = settings.BASE_DIR / 'expert/k.clp'
    catalog_path = settings.BASE_DIR / 'expert/catalog.clp'
    env = clips.Environment()
    env.load(str(path))
    if catalog is None:
        env.load(str(catalog_path))
    env.reset()
    actual_questions = {str(f['id']) for f in env.facts() if f.template.name == 'question'}
    if actual_questions != set(QMAP):
        raise RuntimeError('Анкета не соответствует вопросам CLIPS. Обновите комплект файлов проекта.')
    for fact in env.facts():
        if fact.template.name == 'run-mode':
            fact.modify_slots(value=clips.Symbol('web'))
    if catalog is not None:
        template = env.find_template('car')
        for car in catalog:
            if car.get('is_demo'):
                continue
            template.assert_fact(**{
                'code': car['code'], 'body': car['body'], 'name': car['name'],
                'group': clips.Symbol(car['rule_group']),
                'new-price': car.get('new_price') or 0, 'used-price': car.get('used_price') or 0,
                'seats': car['seats'] if car.get('seats') is not None else -1,
                'transmission': car['transmission'], 'weight': float(car['model_weight']),
                'rear-sliding-doors': clips.Symbol('yes' if car.get('rear_sliding_doors') else 'no'),
                'generation': car.get('generation', ''),
                'source': car.get('source', ''),
                'price-date': str(car.get('price_date') or ''),
            })
    template = env.find_template('answer')
    for key, value in answers.items():
        template.assert_fact(question=clips.Symbol(key), value=' '.join(value) if isinstance(value, list) else value)

    rule_trace = []
    for step in range(1, 5001):
        activation = next(env.activations(), None)
        if activation is None:
            break
        rule = activation.name
        if not env.run(1):
            break
        if rule.startswith('type_'):
            stage = 'Выбор кузова'
        elif rule.startswith('restrict_'):
            stage = 'Исключение кузовов'
        elif rule.startswith(('model_', 'prefer_')):
            stage = 'Выбор моделей'
        elif rule.startswith(('filter_', 'check_')):
            stage = 'Исключения и неопределённости'
        elif rule == 'no_body_evidence':
            stage = 'Недостаточно оснований'
        else:
            stage = 'Служебные переходы'
        rule_trace.append({'step': step, 'rule': rule, 'stage': stage})
    else:
        raise RuntimeError('Превышен предел шагов экспертного вывода')
    facts = {}
    for fact in env.facts():
        facts.setdefault(fact.template.name, []).append(dict(fact))
    if not any(str(f['value']) == 'done' for f in facts.get('phase', [])):
        raise RuntimeError('CLIPS не завершил консультацию: проверьте согласованность анкеты и правил.')
    carmap = {c['code']: c for c in facts.get('car', [])}
    band = next(s for s in facts['price-segment'] if s['code'] == answers['q_price_segment'])
    selected_band = {
        'code': band['code'], 'label': band['label'], 'range_label': band['range-label'],
        'min_exclusive': band['min-exclusive'],
        'max_inclusive': None if band['max-inclusive'] < 0 else band['max-inclusive'],
    }
    evidence = [
        item | {'parents': [key for key in item['parents'] if key in answers]}
        for item in facts.get('type-evidence', [])
    ]
    bodies = []
    for body in facts.get('body-result', []):
        components = {key: body[slot] for key, (slot, _) in CRITERIA.items()}
        rules = []
        for source in evidence:
            if source['body'] != body['body']:
                continue
            criterion = source['criterion']
            selected = criterion == 'route' or abs(source['weight'] - components[criterion]) < 1e-9
            label = 'Обязательный участок' if source['required'] == 'yes' else CRITERIA[criterion][1]
            rules.append(source | {'criterion_label': label, 'selected': selected})
        bodies.append({
            'key': body['body'], 'name': BODY_LABELS[body['body']],
            'score': body['score'], 'points': round(body['score'] * 100, 1), 'share': body['share'],
            'breakdown': {key: round(value * 100, 1) for key, value in components.items()},
            'rules': rules,
        })
    bodies.sort(key=lambda b: (-b['score'], b['key']))
    candidates = facts.get('candidate', [])
    model_rules = {candidate['car']: candidate['rule'] for candidate in candidates}
    candidate_counts = Counter(candidate['body'] for candidate in candidates)
    uncertainties = defaultdict(list)
    for uncertainty in facts.get('uncertainty', []):
        uncertainties[uncertainty['offer']].append(uncertainty)
    offers = []
    for result in facts.get('result', []):
        car = carmap[result['car']]
        offers.append(result | {
            'name': car['name'], 'body': car['body'], 'body_name': BODY_LABELS[car['body']],
            'generation': car['generation'], 'source': car['source'],
            'price_date': car['price-date'], 'score': round(result['score'], 4),
            'points': round(result['score'] * 100, 1), 'model_weight': car['weight'],
            'kind_label': 'Новый' if result['kind'] == 'new' else 'Подержанный',
            'uncertainties': uncertainties.get(result['offer'], []),
            'model_rule': model_rules[result['car']],
        })
    offers.sort(key=lambda r: (
        r['status'] != 'confirmed', -r['score'], r['rear-access-match'] != 'yes', r['price'], r['offer'],
    ))
    unique = []
    seen = set()
    by_body = {body['key']: [] for body in bodies}
    for offer in offers:
        if offer['car'] not in seen:
            seen.add(offer['car'])
            unique.append(offer)
            by_body[offer['body']].append(offer)
    for body in bodies:
        body['offers'] = by_body[body['key']]
        body['candidate_count'] = candidate_counts[body['key']]
    input_facts = [
        {'key': key, 'title': QMAP[key]['title'], 'value': answer_label(key, value)}
        for key, value in answers.items()
    ]
    excluded = []
    for rejection in facts.get('rejection', []):
        cid = rejection['offer'].rsplit('-', 1)[0]
        car = carmap.get(cid, {})
        excluded.append(rejection | {'name': car.get('name', cid), 'body': car.get('body')})
    body_restrictions = [r | {'name': BODY_LABELS.get(r['body'], r['body'])} for r in facts.get('body-restriction', [])]
    stage_counts = Counter(entry['stage'] for entry in rule_trace)
    return {
        'bodies': bodies, 'top_models': unique[:3], 'offers': unique, 'evidence': evidence,
        'inputs': input_facts, 'excluded': excluded, 'body_restrictions': body_restrictions,
        'fired': len(rule_trace), 'version': hashlib.sha256(path.read_bytes() + catalog_path.read_bytes()).hexdigest(),
        'price_segment': selected_band, 'schema_version': SCHEMA_VERSION,
        'catalog_alternative': bool(facts.get('catalog-alternative')),
        'rule_trace': rule_trace, 'diagnostics': facts.get('diagnostic', []),
        'trace_summary': [{'stage': stage, 'count': count} for stage, count in stage_counts.items()],
    }
