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
