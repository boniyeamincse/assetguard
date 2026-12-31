from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.accounts.selectors.users import active_users, count_users, search_users
from apps.accounts.services.users import change_many, update_user

User = get_user_model()
PROFILE = reverse('accounts:profile')


class AccountAgeTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()
        cls.admin = User.objects.create_user('admin', 'admin@example.com', 'right-password', role_id='super_admin')
        cls.rina = User.objects.create_user('rina', 'rina@example.com', 'right-password')

    def end(self, days):
        User.objects.filter(pk=self.rina.pk).update(expires_on=self.today + timedelta(days=days))


class EndDateTests(AccountAgeTestCase):
    def sign_in(self):
        self.client.post(reverse('accounts:login'), {'username': 'rina', 'password': 'right-password'})
        return self.client.get(PROFILE).status_code == 200

    def test_sign_in_works_until_the_last_day(self):
        for days, works in ((1, True), (0, True), (-1, False)):
            with self.subTest(days=days):
                self.client.logout()
                self.end(days)
                self.assertEqual(self.sign_in(), works)

    def test_an_open_session_ends(self):
        self.client.force_login(self.rina)
        self.assertEqual(self.client.get(PROFILE).status_code, 200)
        self.end(-1)
        self.assertIn('login', self.client.get(PROFILE).url)

    def test_expired_users_are_not_offered_or_counted_as_active(self):
        self.end(-1)
        self.assertNotIn(self.rina, active_users())
        counts = count_users()
        self.assertEqual((counts['active'], counts['expired'], counts['inactive']), (1, 1, 0))
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('accounts:user_list'), {'active': 'expired'}), 'Ended')

    def test_a_past_day_is_refused_but_an_old_one_may_stay(self):
        past = self.today - timedelta(days=1)
        with self.assertRaises(ValidationError):
            update_user(actor=self.admin, user_id=self.rina.pk, changes={'expires_on': past})
        self.end(-1)
        self.client.force_login(self.admin)
        data = {'email': 'rina@example.com', 'first_name': 'r', 'last_name': 'x', 'role': 'software_team'}
        data |= {'is_active': 'on', 'expires_on': past.isoformat(), 'phone': '5'}
        self.client.post(reverse('accounts:user_edit', args=[self.rina.pk]), data)
        self.rina.refresh_from_db()
        self.assertEqual((self.rina.phone, self.rina.expires_on), ('5', past))

    def test_super_admins_have_no_end_date(self):
        with self.assertRaises(ValidationError):
            update_user(actor=self.admin, user_id=self.admin.pk, changes={'expires_on': self.today})
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=self.admin.pk).update(expires_on=self.today)

        self.end(5)
        role = Role.objects.get(pk='super_admin')
        done, refused = change_many(
            actor=self.admin,
            users=[self.rina],
            change=lambda pk: update_user(actor=self.admin, user_id=pk, changes={'role': role}),
        )
        self.assertEqual((done, list(refused)), (0, ['rina']))


class UnusedTests(AccountAgeTestCase):
    def test_counts_from_the_last_sign_in_or_the_creation(self):
        now = timezone.now()
        for name, created, signed_in in (('old', 100, None), ('new', 5, None), ('away', 200, 91), ('here', 200, 89)):
            user = User.objects.create_user(name)
            last_login = signed_in and now - timedelta(days=signed_in)
            User.objects.filter(pk=user.pk).update(created_at=now - timedelta(days=created), last_login=last_login)
        self.assertEqual({user.username for user in search_users(active='unused')}, {'old', 'away'})
        User.objects.filter(username='old').update(is_active=False)
        self.assertEqual(count_users()['unused'], 1)
