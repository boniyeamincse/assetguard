from datetime import timedelta

from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset
from apps.dashboard.models import DailySnapshot
from apps.teams.models import Team
from apps.vulnerabilities.models import Vulnerability
from tests.test_permissions import PermissionTestCase


class OverviewTests(PermissionTestCase):
    def page(self, role='admin', **params):
        self.client.force_login(self.people[role])
        with CaptureQueriesContext(connection) as calls:
            response = self.client.get(reverse('dashboard:dashboard'), params)
        self.assertLessEqual(len(calls), 15)
        return response.context

    def test_links_for_each_role(self):
        for role in self.people:
            with self.subTest(role=role):
                ctx = self.page(role)
                for row in [*ctx['stats'], *ctx['ages'], *ctx['severities']]:
                    self.assertEqual(self.client.get(row['url']).context['paginator'].count, row['value'])
                for row in ctx['ranking']:
                    asset = self.client.get(row['url']).context['asset']
                    self.assertEqual(row['value'], asset.calculate_risk_score())

    def test_ranking_ages_and_filters(self):
        team = Team.objects.first()
        asset = Asset.objects.get(asset_name='owned')
        asset.criticality = 'low'
        asset.save()
        now = timezone.now()
        for days in [0, 7, 8, 30, 31, 90, 91]:
            Vulnerability.objects.create(
                asset=asset,
                assigned_team=team,
                created_at=now - timedelta(days=days),
                title=str(days),
                bug_type='xss',
                severity='high',
                due_date=now - timedelta(days=days + 1),
            )
        ctx = self.page(team=team.pk, criticality='low', period='90')
        self.assertEqual([r['value'] for r in ctx['ages']], [2, 2, 2, 1])
        self.assertEqual(ctx['oldest'].title, '91')
        self.assertEqual(ctx['ranking'][0]['value'], 49)
        self.assertEqual(self.client.get(ctx['ranking'][0]['url']).context['asset'].calculate_risk_score(), 49)
        for row in [*ctx['stats'], *ctx['ages'], *ctx['severities']]:
            self.assertEqual(self.client.get(row['url']).context['paginator'].count, row['value'])
        for i in range(12):
            other = Asset.objects.create(asset_name=str(i), asset_type='api')
            Vulnerability.objects.create(asset=other, severity='low', bug_type='xss', title=str(i))
        ranking = self.page()['ranking']
        self.assertEqual(len(ranking), 10)
        self.assertEqual(ranking[0]['label'], 'owned')

    def test_snapshot_is_repeatable(self):
        call_command('take_daily_snapshot')
        rows = list(DailySnapshot.objects.order_by('pk').values())
        self.assertEqual(len(rows), 15)
        call_command('take_daily_snapshot')
        self.assertEqual(list(DailySnapshot.objects.order_by('pk').values()), rows)
        self.assertEqual(DailySnapshot.objects.get(team=None, severity='critical').open_count, 4)

    def test_change_is_written_in_words(self):
        start = timezone.localdate() - timedelta(days=30)
        self.assertIn('No comparison yet', self.page()['stats'][0]['note'])
        now = self.page()['stats'][0]['value']
        rows = [DailySnapshot(date=start, severity=key, open_count=0) for key in ('critical', 'high')]
        rows = DailySnapshot.objects.bulk_create(rows)
        for before, words in [(now + 3, '3 fewer than'), (now - 1, '1 more than'), (now, 'No change since')]:
            with self.subTest(words=words):
                DailySnapshot.objects.filter(pk=rows[0].pk).update(open_count=before)
                self.assertTrue(self.page()['stats'][0]['note'].startswith(words))
        self.assertIn('not kept', self.page('owner')['stats'][0]['note'])

    def test_no_data(self):
        ctx = self.page(criticality='critical')
        self.assertFalse(ctx['ranking'])
        self.assertEqual(sum(row['value'] for row in ctx['ages']), 0)
