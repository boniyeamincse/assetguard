import django.db.models.functions.text
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0006_user_must_change_password'),
    ]

    operations = [
        migrations.CreateModel(
            name='Role',
            fields=[
                ('code', models.SlugField(max_length=50, primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=60)),
                ('description', models.CharField(blank=True, max_length=200)),
                ('kind', models.CharField(choices=[('account', 'Account role'), ('team', 'Team role')], default='account', editable=False, max_length=10)),
                ('scope', models.CharField(choices=[('all', 'All records'), ('own', 'Only their own work')], default='own', max_length=10, verbose_name='applies to')),
                ('permissions', models.JSONField(blank=True, default=list)),
                ('is_system', models.BooleanField(default=False, editable=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'ordering': ['-is_system', 'created_at', 'name'],
                'constraints': [models.UniqueConstraint(django.db.models.functions.text.Lower('name'), name='accounts_role_unique_name', violation_error_message='Another role has this name.')],
            },
        ),
    ]
