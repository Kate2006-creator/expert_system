import clips
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from selection.models import Car


class Command(BaseCommand):
    help = 'Синхронизирует комплектации из catalog.clp с подбором.'

    @transaction.atomic
    def handle(self, *args, **options):
        env = clips.Environment()
        env.load(str(settings.BASE_DIR / 'expert/k.clp'))
        env.load(str(settings.BASE_DIR / 'expert/catalog.clp'))
        try:
            env.find_defined_facts('verified-catalog')
        except LookupError as error:
            raise CommandError('В catalog.clp отсутствует блок verified-catalog.') from error
        env.reset()
        cars = [fact for fact in env.facts() if fact.template.name == 'car']
        file_codes = {car['code'] for car in cars}
        if len(file_codes) != len(cars):
            raise CommandError('В catalog.clp повторяются коды комплектаций.')

        existing_codes = set(Car.objects.values_list('code', flat=True))
        new_records = []
        for car in cars:
            if car['code'] in existing_codes:
                continue
            record = Car(
                code=car['code'], name=car['name'], generation=car['generation'], body=car['body'],
                segment=car['group'].rsplit('_', 1)[-1],
                new_price=car['new-price'] or None, used_price=car['used-price'] or None,
                seats=car['seats'], transmission=car['transmission'], model_weight=car['weight'],
                rear_sliding_doors=car['rear-sliding-doors'] == 'yes',
                source=car['source'], price_date=car['price-date'],
                is_demo=False, catalog_state=Car.CatalogState.LISTED,
            )
            record.full_clean(validate_unique=False)
            new_records.append(record)

        Car.objects.bulk_create(new_records)
        removed = Car.objects.filter(catalog_state=Car.CatalogState.LISTED).exclude(
            code__in=file_codes,
        ).update(catalog_state=Car.CatalogState.REMOVED)
        restored = Car.objects.filter(catalog_state=Car.CatalogState.REMOVED, code__in=file_codes).update(
            catalog_state=Car.CatalogState.LISTED,
        )
        archived = Car.objects.filter(active=True, is_demo=True).update(active=False)
        self.stdout.write(self.style.SUCCESS(
            f'Добавлено комплектаций: {len(new_records)}. Убрано из каталога: {removed}. '
            f'Возвращено в каталог: {restored}. Отключено учебных записей: {archived}.'
        ))
