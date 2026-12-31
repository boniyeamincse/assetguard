from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from apps.accounts.forms import MAX_PICTURE_SIZE
from apps.accounts.models import SignInFailure
from apps.accounts.services import sign_in

User = get_user_model()
CHANGE = reverse('accounts:change_password')


class AccountTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin', 'admin@example.com', 'right-password', role_id='super_admin')
        cls.rina = User.objects.create_user('rina', 'rina@example.com', 'right-password')

    def post(self, name, user, client=None):
        return (client or self.client).post(reverse(f'accounts:{name}', args=[user.pk]))


class ResetPasswordTests(AccountTestCase):
    def setUp(self):
        self.client.force_login(self.admin)

    def reset(self):
        response = self.post('user_reset_password', self.rina)
        self.rina.refresh_from_db()
        return response

    def test_temporary_password_is_shown_once_and_must_be_changed(self):
        response = self.reset()
        password = response.context['password']
        self.assertContains(response, password)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertTrue(self.rina.must_change_password)
        client = self.client_class()
        self.assertFalse(client.login(username='rina', password='right-password'))
        self.assertTrue(client.login(username='rina', password=password))
        self.assertRedirects(client.get(reverse('dashboard:dashboard')), CHANGE)

    def test_ends_sessions_and_the_sign_in_limit(self):
        client = self.client_class()
        client.force_login(self.rina)
        attacker = self.client_class()
        for _ in range(sign_in.PAIR_LIMIT):
            attacker.post(reverse('accounts:login'), {'username': 'rina', 'password': 'wrong'})
        self.reset()
        self.assertEqual(client.get(reverse('accounts:profile')).status_code, 302)
        self.assertEqual(SignInFailure.objects.count(), 0)

    def test_own_password_is_changed_on_the_normal_page(self):
        self.assertRedirects(self.post('user_reset_password', self.admin), CHANGE)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password('right-password'))


class ActionTests(AccountTestCase):
    actions = ('user_activate', 'user_deactivate', 'user_reset_password')

    def test_get_changes_nothing(self):
        self.client.force_login(self.admin)
        for action in self.actions:
            with self.subTest(action=action):
                response = self.client.get(reverse(f'accounts:{action}', args=[self.rina.pk]))
                self.assertEqual(response.status_code, 405)

    def test_only_people_who_manage_users_may_use_them(self):
        security = User.objects.create_user('security', role_id='security_team')
        for user, status in ((None, 302), (security, 403)):
            client = self.client_class()
            if user:
                client.force_login(user)
            for action in self.actions:
                with self.subTest(user=user, action=action):
                    self.assertEqual(self.post(action, self.rina, client).status_code, status)
        self.rina.refresh_from_db()
        self.assertTrue(self.rina.is_active and self.rina.check_password('right-password'))

    def test_deactivate_and_activate(self):
        self.client.force_login(self.admin)
        for action, expected in (('user_deactivate', False), ('user_activate', True)):
            self.post(action, self.rina)
            self.rina.refresh_from_db()
            self.assertEqual(self.rina.is_active, expected)


class ChangePasswordTests(AccountTestCase):
    def change(self, old='right-password', new='Another-long-1', repeat=None):
        data = {'old_password': old, 'new_password1': new, 'new_password2': repeat or new}
        return self.client.post(CHANGE, data)

    def setUp(self):
        User.objects.filter(pk=self.rina.pk).update(must_change_password=True)
        self.client.force_login(self.rina)

    def test_only_change_and_sign_out_work_until_changed(self):
        for name in ('dashboard:dashboard', 'accounts:profile', 'assets:asset_list'):
            with self.subTest(name=name):
                self.assertRedirects(self.client.get(reverse(name)), CHANGE)
        self.assertContains(self.client.get(CHANGE), 'Choose your own password to continue.')
        self.assertRedirects(self.client.post(reverse('accounts:logout')), reverse('accounts:login'))

    def test_change_opens_the_site_and_ends_other_sessions(self):
        other = self.client_class()
        other.force_login(self.rina)
        self.assertRedirects(self.change(), reverse('accounts:profile'))
        self.assertEqual(self.client.get(reverse('dashboard:dashboard')).status_code, 200)
        self.assertIn('login', other.get(reverse('accounts:profile')).url)

    def test_errors_are_shown(self):
        for data, message in (
            ({'old': 'wrong'}, 'Your old password was entered incorrectly'),
            ({'repeat': 'different'}, 'didn’t match'),
            ({'new': '12345'}, 'too short'),
            ({'new': 'right-password'}, 'Choose a password you are not using now.'),
        ):
            with self.subTest(message=message):
                self.assertContains(self.change(**data), message)
        self.rina.refresh_from_db()
        self.assertTrue(self.rina.must_change_password)


class UserPagesTests(AccountTestCase):
    def setUp(self):
        self.client.force_login(self.admin)

    def test_new_user_must_change_the_password_from_the_administrator(self):
        data = {'username': 'karim', 'email': 'karim@example.com', 'first_name': 'Karim', 'last_name': 'x'}
        data |= {'role': 'software_team', 'password1': 'Given-by-admin-1', 'password2': 'Given-by-admin-1'}
        response = self.client.post(reverse('accounts:user_create'), data)
        karim = User.objects.get(username='karim')
        self.assertRedirects(response, reverse('accounts:user_detail', args=[karim.pk]))
        self.assertTrue(karim.must_change_password and karim.check_password('Given-by-admin-1'))
        self.assertEqual(karim.role_id, 'software_team')

    def test_page_links_keep_the_filters(self):
        User.objects.bulk_create(User(username=f'u{n}', role_id='software_team') for n in range(21))
        response = self.client.get(reverse('accounts:user_list'), {'role': 'software_team', 'active': 'active'})
        self.assertContains(response, '?role=software_team&amp;active=active&amp;page=2')

    def test_profile_picture_must_be_a_small_image(self):
        image = BytesIO()
        Image.new('RGB', (1, 1)).save(image, 'PNG')
        for content, accepted in (
            (image.getvalue(), True),
            (b'<script>', False),
            (image.getvalue() + b'0' * MAX_PICTURE_SIZE, False),
        ):
            with self.subTest(size=len(content)):
                data = {'first_name': 'a', 'last_name': 'b', 'email': 'admin@example.com'}
                data['profile_picture'] = SimpleUploadedFile('p.png', content, 'image/png')
                response = self.client.post(reverse('accounts:profile'), data)
                self.assertEqual(response.status_code, 302 if accepted else 200)
