from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import SystemSetting

User = get_user_model()


class SettingsPageTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_user(
            username='settingsadmin',
            email='settingsadmin@example.com',
            password='testpass123',
            role_id='super_admin',
            is_superuser=True,
            is_staff=True,
        )
        self.client.force_login(self.superuser)

    def test_settings_index_redirects_to_general_settings_for_superuser(self):
        response = self.client.get(reverse('settings:settings_index'))
        self.assertRedirects(response, reverse('settings:general_settings'))

    def test_platform_settings_page_loads_for_superuser(self):
        response = self.client.get(reverse('settings:platform_settings'))
        self.assertEqual(response.status_code, 200)

    def test_server_monitor_uses_saved_platform_settings(self):
        SystemSetting.objects.create(key='app_name', value='AssetGuard Pro', setting_type='string')
        SystemSetting.objects.create(key='app_version', value='3.1', setting_type='string')
        SystemSetting.objects.create(key='organization', value='Demo Org', setting_type='string')

        response = self.client.get(reverse('settings:server_monitor'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'AssetGuard Pro')
        self.assertContains(response, '3.1')
        self.assertContains(response, 'Demo Org')

    def test_settings_apply_and_reject_invalid_changes_atomically(self):
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.vulnerabilities.services.evidence_files import validate_upload

        url = reverse('settings:general_settings')
        for key, value in [
            ('support_email', 'bad'),
            ('time_zone', 'Invalid/Place'),
            ('sla_high_days', '0'),
            ('sla_low_days', 'abc'),
            ('audit_retention_days', '364'),
            ('evidence_mb', '6'),
            ('evidence_mb', '0'),
        ]:
            with self.subTest(key=key):
                self.assertEqual(self.client.post(url, {key: value, 'organization': 'No'}).status_code, 422)
                self.assertFalse(SystemSetting.objects.exists())
        self.assertEqual(
            self.client.post(
                url,
                {
                    'organization': 'North',
                    'support_email': 'help@example.org',
                    'time_zone': 'Europe/Paris',
                    'evidence_mb': 1,
                },
            ).status_code,
            302,
        )
        page = self.client.get(reverse('dashboard:dashboard'))
        self.assertContains(page, 'North')
        self.assertContains(page, 'mailto:help@example.org')
        self.assertEqual(page.context['request'].site.time_zone, 'Europe/Paris')
        with self.assertRaises(ValidationError):
            validate_upload(SimpleUploadedFile('a.txt', b'a' * (1024**2 + 1)))

    def test_legacy_pages_offer_only_effective_options(self):
        for name in ['platform', 'security', 'notification', 'general']:
            page = self.client.get(reverse(f'settings:{name}_settings'))
            self.assertContains(page, 'name="sla_critical_days"')
            self.assertNotContains(page, 'name="force_https"')
            self.assertNotContains(page, 'name="enable_email"')
        self.assertFalse(SystemSetting.objects.exists())

    def test_service_rejects_unknown_invalid_and_unauthorized_changes(self):
        from django.core.exceptions import PermissionDenied, ValidationError

        from .services import save_settings

        for values in [{'organization': 'North', 'sla_medium_days': -1}, {'force_https': True}]:
            with self.assertRaises(ValidationError):
                save_settings(self.superuser, **values)
        viewer = User.objects.create_user('viewer', 'viewer@example.org', role_id='management_viewer')
        with self.assertRaises(PermissionDenied):
            save_settings(viewer, sla_critical_days=12)
        self.assertFalse(SystemSetting.objects.exists())

    def test_raw_admin_edits_use_validated_page(self):
        url = reverse('admin:settings_systemsetting_add')
        response = self.client.post(url, {'key': 'evidence_mb', 'value': '200', 'setting_type': 'integer'})
        self.assertRedirects(response, reverse('settings:general_settings'))
        self.assertFalse(SystemSetting.objects.exists())
