from django.db import migrations

ADDED = ['scans.view', 'scans.run']


def give_to_security_team(apps, schema_editor):
    for role in apps.get_model('accounts', 'Role').objects.filter(code='security_team'):
        role.permissions = role.permissions + [code for code in ADDED if code not in role.permissions]
        role.save(update_fields=['permissions'])


def take_from_all(apps, schema_editor):
    for role in apps.get_model('accounts', 'Role').objects.all():
        role.permissions = [code for code in role.permissions if not code.startswith('scans.')]
        role.save(update_fields=['permissions'])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0011_target_permissions'),
    ]

    operations = [migrations.RunPython(give_to_security_team, take_from_all)]
