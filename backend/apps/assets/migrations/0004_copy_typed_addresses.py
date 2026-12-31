from django.db import migrations

from apps.assets.services.addresses import typed_addresses


def copy(apps, schema_editor):
    """Copy the domain and server IP. The two columns stay until a later release."""
    Asset, Address = apps.get_model('assets', 'Asset'), apps.get_model('assets', 'Address')
    taken = set()
    for asset in Asset.objects.exclude(domain='', server_ip='').order_by('pk').iterator():
        for position, (value, kind) in enumerate(typed_addresses(asset.domain, asset.server_ip).items()):
            identifies = position == 0 and value not in taken
            taken |= {value} if identifies else set()
            Address.objects.create(asset=asset, kind=kind, value=value, identifies=identifies)


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0003_addresses_and_services'),
    ]

    operations = [migrations.RunPython(copy, migrations.RunPython.noop)]
