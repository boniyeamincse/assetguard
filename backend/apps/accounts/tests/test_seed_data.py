from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.teams.models import Membership


class SeedDataTests(TestCase):
    def test_can_run_twice_and_gives_each_team_a_member(self):
        for _ in range(2):
            call_command('seed_data', stdout=StringIO())
        members = Membership.objects.values_list('team__team_name', 'user__username', 'role_id')
        self.assertCountEqual(
            members,
            [
                ('Security Team Alpha', 'security', 'team_leader'),
                ('Software Development', 'software', 'team_leader'),
                ('Software Development', 'developer', 'team_member'),
                ('Management', 'management', 'team_leader'),
            ],
        )
