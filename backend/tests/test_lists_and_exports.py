import csv
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset
from apps.assets.selectors.assets import visible_assets
from apps.assets.views import AssetListView
from apps.teams.models import Membership, Team
from apps.teams.views import TeamListView
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.views import VulnerabilityListView

OPEN = {'new', 'triaged', 'assigned', 'in_progress', 'fixed', 'ready_for_retest', 'retesting', 'reopened'}


class ListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user('admin', 'admin@example.com', role_id='super_admin')
        cls.asset = Asset.objects.create(asset_name='demo', asset_type='api')
        cls.yesterday = timezone.now() - timedelta(days=1)

    def setUp(self):
        self.client.force_login(self.user)

    def report(self, status, **details):
        return Vulnerability.objects.create(
            asset=self.asset, bug_type='xss', severity='high', status=status, due_date=self.yesterday, **details
        )

    def test_retest_pending_matches_dashboard_and_keeps_filter(self):
        for i in range(21):
            self.report('ready_for_retest', title=f'pending {i}')
        self.report('retesting', title='under review')
        self.report('closed', title='done')
        page = self.client.get(reverse('vulnerabilities:vulnerability_list'), {'filter': 'ready_for_retest'})
        count = self.client.get(reverse('dashboard:dashboard')).context['retest_pending']
        self.assertEqual(count, 21)
        self.assertEqual(page.context['paginator'].count, count)
        self.assertContains(page, '?filter=ready_for_retest&amp;page=2')
        self.assertEqual({v.status for v in page.context['vulnerabilities']}, {'ready_for_retest'})

    def test_open_filter_counts_risk_and_overdue_follow_sta4(self):
        for code, _ in Vulnerability.STATUS_CHOICES:
            self.report(code, title=code)
        page = self.client.get(reverse('vulnerabilities:vulnerability_list'), {'filter': 'open'})
        self.assertCountEqual([v.status for v in page.context['vulnerabilities']], OPEN)
        for item in Vulnerability.objects.all():
            self.assertEqual(item.is_overdue(), item.status in OPEN, item.status)
        dashboard = self.client.get(reverse('dashboard:dashboard')).context
        self.assertEqual(dashboard['high_open'], len(OPEN))
        self.assertEqual(dashboard['overdue'], len(OPEN))
        asset = visible_assets(self.user).get()
        self.assertEqual(asset.get_open_vulnerability_count(), len(OPEN))
        self.assertEqual(asset.calculate_risk_score(), 7 * len(OPEN))

    def test_csv_neutralizes_spreadsheet_cells_and_preserves_ordinary_text(self):
        self.asset.asset_name = ' +5'
        self.asset.save()
        self.user.first_name = '@name'
        self.user.save()
        titles = ['=1+2', '+1', '-1', '@x', '\tvalue', '\rvalue', '\nvalue', '  =5', 'normal, "text"']
        for title in titles:
            self.report('new', title=title, assigned_to=self.user)
        response = self.client.get(reverse('reports:export_csv'))
        rows = list(csv.reader(StringIO(response.content.decode(), newline='')))
        self.assertEqual(len(rows), len(titles) + 1)
        self.assertCountEqual([row[1] for row in rows[1:]], ["'" + t for t in titles[:-1]] + [titles[-1]])
        for row in rows[1:]:
            self.assertEqual((row[2], row[5]), ("' +5", "'@name"))

    def test_pdf_downloads_handle_long_names_and_literal_markup(self):
        self.asset.asset_name = 'A & B <example>' * 12
        self.asset.save()
        self.report('new', title='<example> & text ' * 16)
        for route in ('export_asset_pdf', 'export_vuln_pdf'):
            response = self.client.get(reverse('reports:' + route))
            self.assertEqual(response['Content-Type'], 'application/pdf')
            self.assertTrue(response.content.startswith(b'%PDF-'))
            self.assertIn('attachment', response['Content-Disposition'])


class QueryCountTests(TestCase):
    def populate(self, start, stop):
        for i in range(start, stop):
            team = Team.objects.create(team_name=f'team {i}', team_type='software')
            Membership.objects.create(user=self.user, team=team)
            asset = Asset.objects.create(asset_name=f'asset {i}', asset_type='api', software_team=team)
            Vulnerability.objects.create(
                asset=asset,
                title=f'item {i}',
                bug_type='xss',
                severity='high',
                assigned_to=self.user,
                resolved_by=self.user,
                due_date=timezone.now() - timedelta(days=1),
            )

    def counts(self, expected):
        totals = {}
        for route in (
            'assets:asset_list',
            'vulnerabilities:vulnerability_list',
            'teams:team_list',
            'reports:team_report',
            'reports:asset_report',
            'reports:vulnerability_report',
            'reports:overdue_report',
            'reports:export_reports',
            'reports:export_csv',
            'reports:export_asset_pdf',
            'reports:export_vuln_pdf',
        ):
            url = reverse(route)
            with CaptureQueriesContext(connection) as queries:
                response = self.client.get(url)
            self.assertEqual(response.status_code, 200, route)
            if route.endswith('_list'):
                self.assertEqual(len(response.context['object_list']), expected)
            if route == 'reports:team_report':
                self.assertEqual([team.people for team in response.context['teams']], [1] * expected)
            totals[route] = len(queries)
        return totals

    # Force all 100 rows to render so pagination cannot conceal per-row queries.
    @patch.object(AssetListView, 'paginate_by', 100)
    @patch.object(TeamListView, 'paginate_by', 100)
    @patch.object(VulnerabilityListView, 'paginate_by', 100)
    def test_queries_for_ten_and_one_hundred_records(self):
        self.user = get_user_model().objects.create_user('admin', 'admin@example.com', role_id='super_admin')
        self.client.force_login(self.user)
        self.populate(0, 10)
        small = self.counts(10)
        self.populate(10, 100)
        large = self.counts(100)
        for route, count in small.items():
            with self.subTest(route=route):
                self.assertEqual(count, large[route])
