from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.assets.models import Asset
from apps.targets.models import Target
from apps.teams.models import Team
from apps.vulnerabilities.models import Vulnerability


class PageTests(TestCase):
    """Every page renders for a super admin and requires login."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser('admin', 'admin@example.com', 'x')
        team = Team.objects.create(team_name='team', team_type='software')
        asset = Asset.objects.create(asset_name='asset', asset_type='api')
        vulnerability = Vulnerability.objects.create(
            asset=asset, title='title', description='d', bug_type='xss', severity='high', assigned_to=cls.admin
        )
        plain = [
            'dashboard:dashboard',
            'accounts:profile',
            'accounts:change_password',
            'accounts:user_list',
            'accounts:user_create',
            'teams:team_list',
            'teams:team_create',
            'assets:asset_list',
            'assets:asset_create',
            'vulnerabilities:vulnerability_list',
            'vulnerabilities:vulnerability_create',
            'notifications:notification_list',
            'audit:audit_logs',
            'settings:platform_settings',
            'settings:general_settings',
            'settings:server_monitor',
            'settings:notification_settings',
            'settings:security_settings',
            'reports:reports_index',
            'reports:asset_report',
            'reports:vulnerability_report',
            'reports:team_report',
            'reports:overdue_report',
            'reports:export_csv',
            'reports:export_reports',
            'reports:export_asset_pdf',
            'reports:export_vuln_pdf',
        ]
        detail = [
            ('accounts:user_detail', cls.admin),
            ('accounts:user_edit', cls.admin),
            ('accounts:user_delete', cls.admin),
            ('teams:team_detail', team),
            ('teams:team_edit', team),
            ('teams:team_delete', team),
            ('assets:asset_detail', asset),
            ('assets:asset_edit', asset),
            ('assets:asset_merge', asset),
            ('assets:asset_delete', asset),
            ('assets:asset_bug_create', asset),
            ('vulnerabilities:vulnerability_detail', vulnerability),
            ('vulnerabilities:vulnerability_edit', vulnerability),
        ]
        target = Target.objects.create(kind='domain', value='example.com', permission_note='Test')
        detail += [('targets:target_detail', target), ('targets:target_edit', target)]
        plain += ['targets:target_list', 'targets:target_create', 'targets:target_import']
        cls.urls = [reverse(name) for name in plain] + [reverse(name, args=[obj.pk]) for name, obj in detail]

    def test_pages_render(self):
        self.client.force_login(self.admin)
        for url in self.urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_pages_require_login(self):
        for url in self.urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)

    def test_dashboard_does_not_claim_that_actions_are_logged(self):
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(reverse('dashboard:dashboard')), 'securely logged')

    def test_every_page_names_itself_in_the_top_bar(self):
        self.client.force_login(self.admin)
        for url in [*self.urls, '/no-such-page/']:
            with self.subTest(url=url):
                page = self.client.get(url)
                if page['Content-Type'].startswith('text/html'):
                    self.assertNotContains(
                        page, '<h5 class="navbar-title">Ariba AssetGuard</h5>', status_code=page.status_code
                    )

    def test_login_page(self):
        self.assertEqual(self.client.get(reverse('accounts:login')).status_code, 200)

    def test_pages_use_only_local_files_and_no_inline_code(self):
        self.client.force_login(self.admin)
        for url in [*self.urls, reverse('accounts:login')]:
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertIn("script-src 'self'", page.headers.get('Content-Security-Policy', ''))
                if not page['Content-Type'].startswith('text/html'):
                    continue
                html = page.content.decode()
                self.assertNotRegex(
                    html,
                    r"""(?:src|href|action)=["'](?:https?:|//|javascript:)|<script(?![^>]* src=)|\son\w+=|<style|\sstyle=['"]""",
                )
