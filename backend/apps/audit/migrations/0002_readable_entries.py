from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('audit', '0001_initial')]

    operations = [
        migrations.AlterModelOptions(name='auditlog', options={'ordering': ['-created_at', '-pk']}),
        migrations.RenameField('auditlog', 'module_name', 'record_type'),
        migrations.AlterField('auditlog', 'record_type', models.CharField(blank=True, max_length=100)),
        migrations.AlterField('auditlog', 'action', models.CharField(db_index=True, max_length=100)),
        migrations.AlterField('auditlog', 'created_at', models.DateTimeField(auto_now_add=True, db_index=True)),
        # Text, because some records have no number. An old empty number becomes empty text.
        migrations.AlterField('auditlog', 'record_id', models.CharField(max_length=64, null=True)),
        migrations.RunSQL(
            "UPDATE audit_auditlog SET record_id = '' WHERE record_id IS NULL", migrations.RunSQL.noop
        ),
        migrations.AlterField('auditlog', 'record_id', models.CharField(blank=True, default='', max_length=64)),
        migrations.AlterField('auditlog', 'record_id', models.CharField(blank=True, max_length=64)),
        migrations.AddField('auditlog', 'user_name', models.CharField(blank=True, default='', max_length=150), False),
        migrations.AddField(
            'auditlog', 'record_label', models.CharField(blank=True, default='', max_length=255), False
        ),
    ]
