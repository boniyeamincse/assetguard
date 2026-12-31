from django.db import migrations


def to_memberships(apps, schema_editor):
    Team = apps.get_model('teams', 'Team')
    Membership = apps.get_model('teams', 'Membership')
    Membership.objects.bulk_create(
        # When they joined was never stored, so it stays empty.
        Membership(team_id=row.team_id, user_id=row.user_id, role_id='team_member', joined_at=None)
        for row in Team.members.through.objects.all()
    )


def to_members(apps, schema_editor):
    Member = apps.get_model('teams', 'Team').members.through
    Membership = apps.get_model('teams', 'Membership')
    Member.objects.bulk_create(Member(team_id=row.team_id, user_id=row.user_id) for row in Membership.objects.all())


class Migration(migrations.Migration):

    dependencies = [
        ('teams', '0002_membership'),
    ]

    operations = [
        migrations.RunPython(to_memberships, to_members),
    ]
