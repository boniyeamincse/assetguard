from django.db import migrations

ADDED = ['targets.view', 'targets.add']


def give_to_security_team(apps, schema_editor):
    for role in apps.get_model('accounts', 'Role').objects.filter(code='security_team'):
        role.permissions = role.permissions + [code for code in ADDED if code not in role.permissions]
        role.save(update_fields=['permissions'])


def take_from_all(apps, schema_editor):
    for role in apps.get_model('accounts', 'Role').objects.all():
        role.permissions = [code for code in role.permissions if not code.startswith('targets.')]
        role.save(update_fields=['permissions'])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0010_user_end_date'),
    ]

    operations = [migrations.RunPython(give_to_security_team, take_from_all)]
