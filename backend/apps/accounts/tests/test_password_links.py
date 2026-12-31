import re
import smtplib
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog

User = get_user_model()
FORGOT, LOGIN = reverse('accounts:forgot_password'), reverse('accounts:login')
LINKS = 'apps.accounts.services.password_links'


@override_settings(EMAIL_ENABLED=True, SITE_URL='https://guard.example.com')
class PasswordLinkTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin', 'admin@example.com', 'right-password', role_id='super_admin')
        cls.rina = User.objects.create_user('rina', 'rina@example.com', 'right-password', first_name='R&D')

    def setUp(self):
        directly = patch(f'{LINKS}._in_background', lambda function, *args: function(*args))
        directly.start()
        self.addCleanup(directly.stop)

    def ask(self, email='RINA@example.com', **extra):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(FORGOT, {'email': email}, **extra)

    def path(self):
        return re.search(r'https://guard\.example\.com(/accounts/choose-password/\S+)', mail.outbox[-1].body)[1]

    def choose(self, path, password='Chosen-text-42'):
        page = self.client.get(path, follow=True)
        if not page.context['validlink']:
            return False
        data = {'new_password1': password, 'new_password2': password}
        self.assertRedirects(self.client.post(page.redirect_chain[-1][0], data), LOGIN, fetch_redirect_response=False)
        return True


class ForgotPasswordTests(PasswordLinkTestCase):
    def test_choose_a_new_password_once(self):
        other = self.client_class()
        other.force_login(self.rina)
        self.ask()
        self.assertEqual(mail.outbox[0].to, ['rina@example.com'])
        self.assertIn('Hello R&D,', mail.outbox[0].body)
        path = self.path()
        self.assertTrue(self.choose(path))
        self.rina.refresh_from_db()
        self.assertTrue(self.rina.check_password('Chosen-text-42'))
        self.assertIn('login', other.get(reverse('accounts:profile')).url)
        self.assertContains(self.client.get(LOGIN), 'Your password is saved.')
        self.assertFalse(self.choose(path))

    def test_the_answer_is_the_same_for_everyone(self):
        User.objects.create_user('left', 'left@example.com', is_active=False)
        yesterday = timezone.localdate() - timedelta(days=1)
        User.objects.create_user('ended', 'ended@example.com', expires_on=yesterday)
        for email in ('rina@example.com', 'nobody@example.com', 'left@example.com', 'ended@example.com'):
            with self.subTest(email=email):
                self.assertRedirects(self.ask(email), reverse('accounts:forgot_password_sent'))
        self.assertEqual(len(mail.outbox), 1)

    def test_a_forged_address_is_not_used(self):
        with override_settings(ALLOWED_HOSTS=['*']):
            self.ask(headers={'host': 'evil.example.com'})
        self.assertNotIn('evil', mail.outbox[0].body)

    def test_limit(self):
        for _ in range(5):
            self.ask()
        self.assertEqual(len(mail.outbox), 3)

    def test_link_ends_after_a_day_and_when_the_user_is_deactivated(self):
        self.ask()
        path = self.path()
        User.objects.filter(pk=self.rina.pk).update(is_active=False)
        self.assertFalse(self.choose(path))
        User.objects.filter(pk=self.rina.pk).update(is_active=True)
        with override_settings(PASSWORD_RESET_TIMEOUT=-1):
            self.assertFalse(self.choose(path))
        self.assertTrue(self.choose(path))

    def test_a_mail_server_failure_shows_nothing(self):
        with patch(f'{LINKS}.EmailMessage.send', side_effect=smtplib.SMTPException), self.assertLogs(LINKS):
            self.assertRedirects(self.ask(), reverse('accounts:forgot_password_sent'))

    def test_the_log_has_no_link(self):
        self.ask()
        token = self.path().split('/')[-2]
        self.assertNotIn(token, str(list(AuditLog.objects.values())))


class InvitationTests(PasswordLinkTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def create(self, **changes):
        data = {'username': 'karim', 'email': 'k@example.com', 'first_name': 'Karim', 'last_name': 'x'}
        data |= {'role': 'software_team', 'invite': 'on'}
        return self.client.post(reverse('accounts:user_create'), data | changes, follow=True)

    def test_invited_user_chooses_a_password_and_signs_in(self):
        self.assertContains(self.create(), 'Send Invitation Again')
        karim = User.objects.get(username='karim')
        self.assertTrue(karim.is_invited)
        self.assertContains(self.client.get(reverse('accounts:user_list'), {'active': 'invited'}), 'Invited, no')
        self.client.logout()
        self.assertTrue(self.choose(self.path()))
        response = self.client.post(LOGIN, {'username': 'karim', 'password': 'Chosen-text-42'})
        self.assertRedirects(response, reverse('dashboard:dashboard'))

    def test_a_password_is_needed_without_an_invitation(self):
        self.assertContains(self.create(invite=''), 'Enter a password, or choose to email an invitation.')
        self.assertFalse(User.objects.filter(username='karim').exists())

    def test_the_user_stays_when_the_email_fails(self):
        with patch(f'{LINKS}.EmailMessage.send', side_effect=ConnectionRefusedError), self.assertLogs(LINKS):
            self.assertContains(self.create(), 'The email could not be sent.')
        self.assertTrue(User.objects.get(username='karim').is_invited)
        self.assertFalse(AuditLog.objects.filter(action='user.link_sent').exists())

    def test_sending_a_link_needs_enough_access(self):
        address = reverse('accounts:user_send_link', args=[self.admin.pk])
        self.assertEqual(self.client.get(address).status_code, 405)
        self.client.force_login(self.rina)
        self.assertEqual(self.client.post(address).status_code, 403)
        self.assertEqual(mail.outbox, [])


@override_settings(EMAIL_ENABLED=False)
class WithoutEmailTests(TestCase):
    def test_nothing_is_offered(self):
        self.assertEqual(self.client.get(FORGOT).status_code, 404)
        self.assertNotContains(self.client.get(LOGIN), 'Forgot')
        admin = User.objects.create_user('admin', 'a@example.com', role_id='super_admin')
        self.client.force_login(admin)
        self.assertNotContains(self.client.get(reverse('accounts:user_create')), 'invitation')
        user = User.objects.create_user('rina', 'r@example.com')
        response = self.client.post(reverse('accounts:user_send_link', args=[user.pk]), follow=True)
        self.assertContains(response, 'Email is not set up on this server.')
