from django.db import migrations, models
from django.db.models import Count, Q
from django.db.models.functions import Lower


def refuse_duplicates(apps, schema_editor):
    """Stop instead of guessing who should keep an address."""
    users = apps.get_model('accounts', 'User').objects.using(schema_editor.connection.alias)
    emails = users.exclude(email='').annotate(lower=Lower('email')).order_by().values('lower')
    duplicates = emails.annotate(total=Count('pk')).filter(total__gt=1).values_list('lower', flat=True)
    lines = [
        f'  {email}: {", ".join(users.filter(email__iexact=email).order_by("pk").values_list("username", flat=True))}'
        for email in sorted(duplicates)
    ]
    if lines:
        raise RuntimeError(
            'These emails belong to more than one user. Nothing was changed. Start the previous version, '
            'give each user a different email, and update again:\n' + '\n'.join(lines)
        )


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0002_user_profile_picture'),
    ]

    operations = [
        migrations.RunPython(refuse_duplicates, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='user',
            constraint=models.UniqueConstraint(
                Lower('email'),
                condition=~Q(email=''),
                name='accounts_user_unique_email',
                violation_error_message='Email already in use.',
            ),
        ),
    ]
