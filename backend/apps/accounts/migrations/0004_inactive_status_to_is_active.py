from django.db import migrations
from django.db.models import Q


def status_to_is_active(apps, schema_editor):
    users = apps.get_model('accounts', 'User').objects.using(schema_editor.connection.alias)
    admins = users.filter(Q(is_superuser=True) | Q(role='super_admin'), is_active=True)
    if admins.exists() and not admins.exclude(status='inactive').exists():
        raise RuntimeError(
            'This update would leave no active Super Admin, because users whose status is Inactive can no longer '
            'sign in. Start the previous version, set the status of a Super Admin to Active, and update again.'
        )
    users.filter(status='inactive').update(is_active=False)


def is_active_to_status(apps, schema_editor):
    users = apps.get_model('accounts', 'User').objects.using(schema_editor.connection.alias)
    users.filter(is_active=False).update(status='inactive')


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0003_unique_email'),
    ]

    operations = [
        migrations.RunPython(status_to_is_active, is_active_to_status),
    ]
