import csv

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import Role
from apps.teams.models import Membership, Team

User = get_user_model()
LIST = reverse('accounts:user_list')


class UserManagementTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin', 'admin@example.com', 'x', role_id='super_admin')
        cls.rina = User.objects.create_user('rina', 'rina@example.com', 'x', department='Payments')
        cls.karim = User.objects.create_user('karim', 'karim@example.com', 'x', is_active=False)
        role = Role.objects.create(code='helpdesk', name='Helpdesk', kind='account', permissions=['users.manage'])
        cls.helper = User.objects.create_user('helper', 'helper@example.com', 'x', role=role)

    def setUp(self):
        self.client.force_login(self.admin)

    def messages(self, response):
        return [str(message) for message in response.context['messages']]


class UserListTests(UserManagementTestCase):
    def names(self, **filters):
        return {user.username for user in self.client.get(LIST, filters).context['users']}

    def test_filters(self):
        User.objects.filter(pk=self.rina.pk).update(must_change_password=True)
        for filters, expected in (
            ({}, {'admin', 'rina', 'karim', 'helper'}),
            ({'active': 'inactive'}, {'karim'}),
            ({'active': 'temporary'}, {'rina'}),
            ({'active': 'never'}, {'rina', 'helper'}),
            ({'department': 'Payments'}, {'rina'}),
        ):
            with self.subTest(filters=filters):
                self.assertEqual(self.names(**filters), expected)

    def test_filter_feedback_and_empty_results(self):
        page = self.client.get(LIST, {'active': 'inactive'})
        self.assertContains(page, 'aria-current="true"', count=1)
        self.assertContains(page, 'aria-label="Search users"')
        empty = self.client.get(LIST, {'search': 'missing-user'})
        self.assertContains(empty, 'No users found')
        self.assertContains(empty, f'href="{LIST}">Clear filters')

    def test_counts_match_the_filters(self):
        counts = self.client.get(LIST).context['counts']
        expected = {
            'total': 4,
            'active': 3,
            'inactive': 1,
            'expired': 0,
            'temporary': 0,
            'invited': 0,
            'never': 2,
            'unused': 0,
        }
        self.assertEqual(counts, expected)

    def test_more_users_do_not_need_more_queries(self):
        team = Team.objects.create(team_name='Payments', team_type='software')
        Membership.objects.create(team=team, user=self.rina)
        self.client.force_login(self.helper)
        with CaptureQueriesContext(connection) as before:
            self.client.get(LIST)
        for n in range(5):
            user = User.objects.create_user(f'u{n}')
            Membership.objects.create(team=team, user=user)
        with CaptureQueriesContext(connection) as after:
            self.client.get(LIST)
        self.assertEqual(len(after), len(before))

    def test_buttons_only_for_users_one_may_change(self):
        self.client.force_login(self.helper)
        page = self.client.get(LIST)
        self.assertNotContains(page, reverse('accounts:user_edit', args=[self.admin.pk]))
        self.assertContains(page, reverse('accounts:user_edit', args=[self.helper.pk]))


class MenuTests(UserManagementTestCase):
    def test_menu_follows_permissions(self):
        for person, shown in ((self.admin, True), (self.rina, False)):
            self.client.force_login(person)
            page = self.client.get(reverse('accounts:profile')).content.decode()
            for name in ('user_list', 'user_create', 'role_list'):
                with self.subTest(person=person.username, name=name):
                    self.assertEqual(reverse(f'accounts:{name}') in page, shown)


class HeaderTests(UserManagementTestCase):
    def test_header_names_the_page(self):
        for name, title in (('user_list', 'User Management'), ('role_list', 'Roles'), ('profile', 'My Profile')):
            with self.subTest(name=name):
                page = self.client.get(reverse(f'accounts:{name}'))
                self.assertContains(page, f'<h5 class="navbar-title">{title}</h5>', html=True)


class BulkTests(UserManagementTestCase):
    def apply(self, action, *users, filters='', **data):
        data |= {'action': action, 'users': [user.pk for user in users]}
        return self.client.post(reverse('accounts:user_bulk') + filters, data, follow=True)

    def test_deactivate_reports_refused_users_and_changes_the_others(self):
        response = self.apply('deactivate', self.rina, self.admin, filters='?role=software_team')
        self.assertRedirects(response, f'{LIST}?role=software_team')
        self.rina.refresh_from_db()
        self.admin.refresh_from_db()
        self.assertEqual((self.rina.is_active, self.admin.is_active), (False, True))
        self.assertCountEqual(
            self.messages(response),
            [
                'Deactivate: 1 done.',
                'admin was not changed. Change your own account on its own page.',
            ],
        )

    def test_activate_and_change_role(self):
        self.apply('activate', self.karim)
        self.apply('change_role', self.karim, self.rina, role='project_owner')
        self.karim.refresh_from_db()
        self.assertTrue(self.karim.is_active)
        self.assertEqual(User.objects.filter(role_id='project_owner').count(), 2)

    def test_nobody_goes_beyond_their_own_access(self):
        self.client.force_login(self.helper)
        self.assertIn('access that you do not have', self.messages(self.apply('deactivate', self.admin))[0])
        self.apply('change_role', self.helper, role='super_admin')
        self.helper.refresh_from_db()
        self.assertEqual(self.helper.role_id, 'helpdesk')
        self.client.force_login(self.rina)
        self.assertEqual(self.apply('activate', self.karim).status_code, 403)

    def test_incomplete_requests_change_nothing(self):
        self.assertEqual(self.messages(self.apply('activate')), ['Tick at least one user first.'])
        self.assertEqual(self.messages(self.apply('', self.rina)), ['Choose an action.'])
        self.assertEqual(self.messages(self.apply('change_role', self.rina)), ['Choose the new role.'])


class SignOutTests(UserManagementTestCase):
    def test_ends_all_sessions_but_keeps_the_account(self):
        browser = self.client_class()
        browser.force_login(self.rina)
        self.client.post(reverse('accounts:user_sign_out', args=[self.rina.pk]))
        self.assertIn('login', browser.get(reverse('accounts:profile')).url)
        self.rina.refresh_from_db()
        self.assertTrue(self.rina.is_active)


class DeleteTests(UserManagementTestCase):
    def test_page_explains_and_deletes(self):
        address = reverse('accounts:user_delete', args=[self.rina.pk])
        self.assertContains(self.client.get(address), 'Deactivate instead')
        self.assertRedirects(self.client.post(address), LIST)
        self.assertFalse(User.objects.filter(pk=self.rina.pk).exists())

    def test_header_shows_the_signed_in_user(self):
        for name in ('user_detail', 'user_edit', 'user_delete'):
            with self.subTest(name=name):
                page = self.client.get(reverse(f'accounts:{name}', args=[self.rina.pk]))
                self.assertEqual(page.context['user'], self.admin)


class ExportTests(UserManagementTestCase):
    def test_uses_the_filters_and_is_safe_in_a_spreadsheet(self):
        User.objects.filter(pk=self.rina.pk).update(first_name='=1+1')
        response = self.client.get(reverse('accounts:user_export'), {'department': 'Payments'})
        rows = list(csv.DictReader(response.content.decode().splitlines()))
        self.assertEqual([(row['Username'], row['First name']) for row in rows], [('rina', "'=1+1")])

    def test_needs_permission(self):
        self.client.force_login(self.rina)
        self.assertEqual(self.client.get(reverse('accounts:user_export')).status_code, 403)
