from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import SignInFailure
from apps.accounts.services import sign_in
from core.utilities import client_address

User = get_user_model()


class SignInLimitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.rina = User.objects.create_user('rina', 'rina@example.com', 'right-password')
        User.objects.create_superuser('root', 'root@example.com', 'right-password')

    def sign_in(self, username='rina', password='wrong', address='192.0.2.1', url='accounts:login'):
        client = self.client_class(REMOTE_ADDR=address)
        response = client.post(reverse(url), {'username': username, 'password': password})
        return response, '_auth_user_id' in client.session

    def fail(self, times, **kwargs):
        for _ in range(times):
            self.sign_in(**kwargs)

    def test_correct_password_is_refused_after_too_many_failures(self):
        self.fail(sign_in.PAIR_LIMIT)
        response, signed_in = self.sign_in(password='right-password')
        self.assertFalse(signed_in)
        self.assertContains(response, 'Too many failed sign-ins.')

    def test_below_the_limit_works_and_success_resets_the_count(self):
        for _ in range(2):
            self.fail(sign_in.PAIR_LIMIT - 1)
            self.assertTrue(self.sign_in(password='right-password')[1])

    def test_email_and_username_count_as_one_account(self):
        self.fail(sign_in.PAIR_LIMIT - 1, username='rina')
        self.fail(1, username='RINA@example.com')
        self.assertFalse(self.sign_in(password='right-password')[1])

    def test_another_address_or_account_is_not_affected(self):
        self.fail(sign_in.PAIR_LIMIT)
        self.assertTrue(self.sign_in(password='right-password', address='192.0.2.2')[1])
        self.assertTrue(self.sign_in(username='root', password='right-password')[1])

    def test_limit_ends_after_the_window(self):
        self.fail(sign_in.PAIR_LIMIT)
        SignInFailure.objects.update(created_at=timezone.now() - sign_in.WINDOW - timedelta(seconds=1))
        self.assertTrue(self.sign_in(password='right-password')[1])

    def test_refused_attempts_do_not_extend_the_limit(self):
        self.fail(sign_in.PAIR_LIMIT + 3)
        self.assertEqual(SignInFailure.objects.count(), sign_in.PAIR_LIMIT)

    def test_one_address_trying_many_accounts(self):
        with patch.object(sign_in, 'WIDE_LIMIT', 3):
            for number in range(3):
                self.sign_in(username=f'unknown{number}')
            self.assertFalse(self.sign_in(password='right-password')[1])

    def test_many_addresses_trying_one_account(self):
        with patch.object(sign_in, 'WIDE_LIMIT', 3):
            for number in range(3):
                self.sign_in(address=f'192.0.2.{number + 10}')
            self.assertFalse(self.sign_in(password='right-password')[1])

    def test_django_admin_has_the_same_limit(self):
        self.fail(sign_in.PAIR_LIMIT, username='root', url='admin:login')
        self.assertFalse(self.sign_in(username='root', password='right-password', url='admin:login')[1])

    def test_unknown_account_gets_the_same_answer(self):
        known, unknown = self.sign_in()[0], self.sign_in(username='nobody')[0]
        self.assertEqual(known.context['form'].non_field_errors(), unknown.context['form'].non_field_errors())
        self.assertContains(known, 'The sign-in details are not correct.')

    def test_typed_text_is_not_stored(self):
        self.sign_in(username='my-secret-typed-by-mistake')
        self.assertNotIn('secret', SignInFailure.objects.get().account)


class ClientAddressTests(TestCase):
    def address(self, **headers):
        return client_address(RequestFactory().get('/', REMOTE_ADDR='192.0.2.1', **headers))

    def test_forwarded_header_is_ignored_unless_enabled(self):
        self.assertEqual(self.address(HTTP_X_FORWARDED_FOR='198.51.100.7'), '192.0.2.1')

    @override_settings(USE_X_FORWARDED_FOR=True)
    def test_only_the_address_added_by_the_proxy_is_used(self):
        self.assertEqual(self.address(HTTP_X_FORWARDED_FOR='203.0.113.9, 198.51.100.7'), '198.51.100.7')
        self.assertIsNone(self.address(HTTP_X_FORWARDED_FOR='nonsense'))
        self.assertEqual(self.address(), '192.0.2.1')


class SignInPageTests(TestCase):
    def test_start_page_leads_to_sign_in_or_dashboard(self):
        self.assertContains(self.client.get('/', follow=True), 'Email or username')
        self.client.force_login(User.objects.create_user('rina'))
        for url in ('/', reverse('accounts:login')):
            with self.subTest(url=url):
                response = self.client.get(url, follow=True)
                self.assertEqual(response.request['PATH_INFO'], reverse('dashboard:dashboard'))

    def test_name_is_shown_before_and_after_sign_in(self):
        self.assertContains(self.client.get(reverse('accounts:login')), '<h1>Ariba AssetGuard</h1>')
        self.client.force_login(User.objects.create_user('rina'))
        self.assertContains(self.client.get(reverse('dashboard:dashboard')), 'Dashboard - Ariba AssetGuard')

    def test_page_loads_nothing_from_the_internet(self):
        self.assertNotContains(self.client.get(reverse('accounts:login')), '//')
