import json

from django import forms
from django.conf import settings

QUESTIONS = json.loads((settings.BASE_DIR / 'expert/questions.json').read_text(encoding='utf-8'))
QMAP = {question['id']: question for question in QUESTIONS}
PRICE_SEGMENTS = json.loads((settings.BASE_DIR / 'expert/price_segments.json').read_text(encoding='utf-8'))
ROAD_QUESTIONS = {'q_rough': 'rough', 'q_offroad': 'offroad'}


def active_questions(answers):
    routes = answers.get('q_routes', [])
    if not isinstance(routes, (list, tuple)):
        routes = []
    skipped = {key for key, route in ROAD_QUESTIONS.items() if route not in routes}
    if len(routes) < 2:
        skipped.add('q_main_route')
    if str(answers.get('n_seats', '')).isdigit() and int(answers['n_seats']) < 3:
        skipped.add('q_access')
    if answers.get('q_cargo') not in ('long', 'bulky'):
        skipped.add('n_cargo_seats')
    return [question for question in QUESTIONS if question['id'] not in skipped]


def question_form(question, data=None, initial=None, answers=None):
    answers = answers or {}
    key = question['id']
    form = forms.Form(data=data, initial={'value': initial})
    if question['kind'] == 'integer':
        minimum, maximum = map(int, question['choices'])
        if key == 'n_cargo_seats':
            maximum = int(answers.get('n_seats', maximum))
        form.fields['value'] = forms.IntegerField(
            label=question['title'], min_value=minimum, max_value=maximum,
            widget=forms.NumberInput(attrs={'inputmode': 'numeric'}),
        )
        return form

    choices = list(zip(question['choices'], question['labels']))
    routes = answers.get('q_routes', [])
    if key == 'q_main_route':
        choices = [(value, label) for value, label in choices if value in routes or value == 'mixed']
    main_route = routes[0] if len(routes) == 1 else answers.get('q_main_route')
    if key in ROAD_QUESTIONS and ROAD_QUESTIONS[key] == main_route:
        choices = [(value, label) for value, label in choices if value != 'avoid']
    cls, widget = (
        (forms.MultipleChoiceField, forms.CheckboxSelectMultiple)
        if question['kind'] == 'multiple' else (forms.ChoiceField, forms.RadioSelect)
    )
    form.fields['value'] = cls(label=question['title'], choices=choices, widget=widget)
    return form


def validated_answer(question, value, answers):
    form = question_form(question, {'value': value}, answers=answers)
    if not form.is_valid():
        raise ValueError(f"Некорректный ответ: {question['id']}")
    return clean_value(question, form.cleaned_data['value'])


def clean_value(question, value):
    if question['kind'] == 'multiple':
        return [option for option in question['choices'] if option in value]
    return str(value)


def validate_answers(answers):
    clean = {}
    for question in QUESTIONS:
        if question not in active_questions(clean):
            continue
        key = question['id']
        if key not in answers:
            raise ValueError('Не завершена анкета')
        clean[key] = validated_answer(question, answers[key], clean)
    return clean


def answer_label(key, value):
    question = QMAP.get(key)
    if not question or 'labels' not in question:
        return str(value)
    labels = dict(zip(question['choices'], question['labels']))
    if question['kind'] == 'multiple':
        return ', '.join(labels[option] for option in value)
    return labels.get(str(value), str(value))
