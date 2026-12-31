from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.accounts.services.users import delete_user, update_user

User = get_user_model()


def create_user(username, **fields):
    fields.setdefault('email', f'{username}@example.com')
    return User.objects.create_user(username, password='right-password', first_name=username, last_name='x', **fields)


class EmailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.rina = create_user('rina')
        cls.karim = create_user('karim')

    def profile_data(self, **changes):
        return {'first_name': 'Rina', 'last_name': 'Akter', 'email': 'rina@example.com', **changes}

    def post_profile(self, **changes):
        self.client.force_login(self.rina)
        response = self.client.post(reverse('accounts:profile'), self.profile_data(**changes))
        self.rina.refresh_from_db()
        return response

    def test_database_refuses_duplicates_ignoring_case(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_user('other', email='RINA@example.com')

    def test_several_users_may_have_no_email(self):
        create_user('one', email='')
        create_user('two', email='')

    def test_profile_refuses_the_email_of_another_user(self):
        response = self.post_profile(email='KARIM@example.com', current_password='right-password')
        self.assertContains(response, 'Email already in use.')
        self.assertEqual(self.rina.email, 'rina@example.com')

    def test_changing_email_needs_the_current_password(self):
        for password in ('', 'wrong'):
            with self.subTest(password=password):
                response = self.post_profile(email='new@example.com', current_password=password)
                self.assertContains(response, 'Enter your current password to change your email.')
                self.assertEqual(self.rina.email, 'rina@example.com')
        self.post_profile(email='new@example.com', current_password='right-password')
        self.assertEqual(self.rina.email, 'new@example.com')

    def test_other_details_do_not_need_the_password(self):
        self.assertRedirects(self.post_profile(phone='123'), reverse('accounts:profile'))
        self.assertEqual((self.rina.first_name, self.rina.phone), ('Rina', '123'))

    def test_profile_cannot_change_role_or_access(self):
        self.post_profile(role_id='super_admin', is_superuser='on', is_staff='on')
        self.assertFalse(self.rina.is_super_admin() or self.rina.is_staff)

    def test_sign_in_with_email_in_any_case_or_username(self):
        for name in ('rina', 'rina@example.com', 'Rina@Example.com'):
            with self.subTest(name=name):
                self.assertTrue(self.client.login(username=name, password='right-password'))


class DeactivationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = create_user('admin', role_id='super_admin')
        cls.rina = create_user('rina')

    def test_deactivated_user_cannot_sign_in(self):
        update_user(actor=self.admin, user_id=self.rina.pk, changes={'is_active': False})
        self.assertFalse(self.client.login(username='rina', password='right-password'))

    def test_old_session_stays_ended_after_reactivation(self):
        self.client.force_login(self.rina)
        other = self.client_class()
        other.force_login(self.admin)
        update_user(actor=self.admin, user_id=self.rina.pk, changes={'is_active': False})
        update_user(actor=self.admin, user_id=self.rina.pk, changes={'is_active': True})
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 302)
        self.assertEqual(other.get(reverse('accounts:profile')).status_code, 200)

    def test_edit_page_ends_sessions(self):
        self.client.force_login(self.rina)
        admin = self.client_class()
        admin.force_login(self.admin)
        data = {'email': 'rina@example.com', 'first_name': 'r', 'last_name': 'x', 'role': 'security_team'}
        admin.post(reverse('accounts:user_edit', args=[self.rina.pk]), data)
        self.rina.refresh_from_db()
        self.assertFalse(self.rina.is_active)
        self.assertNotIn('_auth_user_id', self.client.session)


class LastSuperAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = create_user('admin', role_id='super_admin')
        create_user('inactive', role_id='super_admin', is_active=False)
        create_user('security')
        cls.security = Role.objects.get(pk='security_team')

    def test_last_super_admin_is_protected(self):
        for changes in ({'is_active': False}, {'role': self.security}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                update_user(actor=self.admin, user_id=self.admin.pk, changes=changes)
        with self.assertRaises(ValidationError):
            delete_user(actor=self.admin, user_id=self.admin.pk)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active and self.admin.is_super_admin())

    def test_other_details_of_the_last_super_admin_can_change(self):
        update_user(
            actor=self.admin, user_id=self.admin.pk, changes={'phone': '1', 'role': self.admin.role, 'is_active': True}
        )

    def test_allowed_when_another_super_admin_is_active(self):
        create_user('second', role_id='super_admin')
        update_user(actor=self.admin, user_id=self.admin.pk, changes={'is_active': False})

    def test_superuser_can_lose_the_role(self):
        root = User.objects.create_superuser('root', 'root@example.com', 'x')
        update_user(actor=self.admin, user_id=root.pk, changes={'role': self.security})
        root.refresh_from_db()
        self.assertFalse(root.is_super_admin())

    def test_pages_explain_the_refusal(self):
        self.client.force_login(self.admin)
        message = 'At least one active Super Admin must remain.'
        data = {'email': 'admin@example.com', 'first_name': 'a', 'last_name': 'x', 'role': 'security_team'}
        edit = self.client.post(reverse('accounts:user_edit', args=[self.admin.pk]), {**data, 'is_active': 'on'})
        self.assertContains(edit, message)
        delete = self.client.post(reverse('accounts:user_delete', args=[self.admin.pk]), follow=True)
        self.assertContains(delete, message)
        deactivate = self.client.post(reverse('accounts:user_deactivate', args=[self.admin.pk]), follow=True)
        self.assertContains(deactivate, message)

    def test_deleting_another_user_is_confirmed(self):
        self.client.force_login(self.admin)
        user = User.objects.get(username='security')
        response = self.client.post(reverse('accounts:user_delete', args=[user.pk]), follow=True)
        self.assertContains(response, 'deleted successfully')

    def test_django_admin_cannot_bypass_the_rules(self):
        root = User.objects.create_superuser('root', 'root@example.com', 'x')
        self.client.force_login(root)
        url = reverse('admin:accounts_user_change', args=[root.pk])
        self.client.post(
            url, {'username': 'root', 'email': 'root@example.com', 'is_staff': 'on', 'role': 'security_team'}
        )
        root.refresh_from_db()
        self.assertTrue(root.is_active and root.is_superuser)
        self.assertEqual(self.client.get(reverse('admin:accounts_user_delete', args=[root.pk])).status_code, 403)


class SimultaneousDeactivationTests(TransactionTestCase):
    serialized_rollback = True  # keeps the built-in roles

    def test_two_super_admins_cannot_remove_each_other(self):
        admins = [create_user('one', role_id='super_admin'), create_user('two', role_id='super_admin')]
        barrier = Barrier(2, timeout=10)

        def deactivate(user):
            try:
                barrier.wait()
                update_user(actor=user, user_id=user.pk, changes={'is_active': False})
            except ValidationError:
                return 'refused'
            finally:
                connection.close()
            return 'done'

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(deactivate, admins), ['done', 'refused'])
        self.assertEqual(User.objects.filter(is_active=True).count(), 1)
