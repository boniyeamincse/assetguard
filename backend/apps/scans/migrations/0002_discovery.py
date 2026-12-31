from django.db import migrations, models


def add_profile(apps, schema_editor):
    apps.get_model('scans', 'Profile').objects.get_or_create(
        name='Discovery', defaults={'kind': 'discovery', 'settings': {'ports': 'common'}, 'is_builtin': True}
    )


class Migration(migrations.Migration):

    dependencies = [
        ('scans', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='scan',
            name='resolved_addresses',
            field=models.JSONField(default=list),
        ),
        migrations.AddField(
            model_name='scan',
            name='tool_versions',
            field=models.JSONField(default=dict),
        ),
        migrations.RunPython(add_profile, migrations.RunPython.noop),
    ]
