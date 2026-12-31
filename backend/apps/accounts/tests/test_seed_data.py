from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.teams.models import Team


class SeedDataTests(TestCase):
    def test_can_run_twice_and_gives_each_team_a_member(self):
        for _ in range(2):
            call_command('seed_data', stdout=StringIO())
        members = dict(Team.objects.values_list('team_name', 'members__username'))
        self.assertEqual(
            members,
            {'Security Team Alpha': 'security', 'Software Development': 'software', 'Management': 'management'},
        )
