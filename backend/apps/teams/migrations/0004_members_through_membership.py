from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Django cannot change the table behind a many-to-many field, so the field is replaced."""

    dependencies = [
        ('teams', '0003_copy_members'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='team',
            name='members',
        ),
        migrations.AddField(
            model_name='team',
            name='members',
            field=models.ManyToManyField(blank=True, related_name='teams', through='teams.Membership', to=settings.AUTH_USER_MODEL),
        ),
    ]
