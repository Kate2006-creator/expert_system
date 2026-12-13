from django.db import migrations


def archive_catalog_entries(apps, schema_editor):
    car = apps.get_model('selection', 'Car')
    codes = (
        'drom-185498-used', 'drom-192613-used', 'drom-264459-used',
        'drom-264466-used', 'drom-455670-used', 'drom-455673-used',
        'drom-528103-new', 'drom-454713-used', 'drom-511294-new',
        'drom-68553-used', 'drom-68554-used', 'drom-414447-used',
        'drom-414871-used', 'drom-510705-new', 'drom-270018-used',
        'drom-173769-used', 'drom-524877-new',
    )
    car.objects.using(schema_editor.connection.alias).filter(code__in=codes).update(active=False)


class Migration(migrations.Migration):
    dependencies = [('selection', '0002_car_rear_sliding_doors')]
    operations = [migrations.RunPython(archive_catalog_entries, migrations.RunPython.noop)]
