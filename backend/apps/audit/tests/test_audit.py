from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.accounts.services.roles import create_role, delete_role, update_role
from apps.accounts.services.users import create_user, delete_user, reset_password, sign_out_user, update_user
from apps.audit.models import AuditLog
from apps.audit.services import record
from apps.teams import services as teams

User = get_user_model()
LOG = reverse('audit:audit_logs')
SECRET = 'A-secret-text-42'


class AuditTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin', 'admin@example.com', SECRET, role_id='super_admin')
        cls.rina = User.objects.create_user('rina', 'rina@example.com', SECRET, first_name='Rina', last_name='A')

    def actions(self):
        return list(AuditLog.objects.order_by('pk').values_list('action', 'record_label'))


class UserEntryTests(AuditTestCase):
    def test_every_change_to_a_user(self):
        role = Role.objects.get(pk='software_team')
        user = create_user(actor=self.admin, password=SECRET, username='karim', email='k@example.com', role=role)
        change = {'role': Role.objects.get(pk='project_owner'), 'is_active': False, 'phone': '12', 'email': user.email}
        update_user(actor=self.admin, user_id=user.pk, changes=change)
        update_user(actor=self.admin, user_id=user.pk, changes={'is_active': True})
        password = reset_password(actor=self.admin, user_id=user.pk)
        sign_out_user(actor=self.admin, user_id=user.pk)
        delete_user(actor=self.admin, user_id=user.pk)
        names = [
            'created',
            'role_changed',
            'deactivated',
            'updated',
            'activated',
            'password_reset',
            'sessions_ended',
            'deleted',
        ]
        self.assertEqual(self.actions(), [(f'user.{name}', 'karim') for name in names])

        changed = AuditLog.objects.get(action='user.role_changed')
        self.assertEqual(changed.changes(), [('Role', 'Software Team', 'Project Owner')])
        self.assertEqual(AuditLog.objects.get(action='user.updated').new_value, {'phone': '12'})
        entries = str(list(AuditLog.objects.values()))
        for secret in (SECRET, password, 'pbkdf2'):
            self.assertNotIn(secret, entries)

    def test_nothing_changed_leaves_no_entry(self):
        update_user(actor=self.admin, user_id=self.rina.pk, changes={'phone': ''})
        self.assertEqual(self.actions(), [])

    def test_a_refused_change_leaves_no_entry(self):
        response = self.client_class()
        response.force_login(self.admin)
        response.post(reverse('accounts:user_deactivate', args=[self.admin.pk]))
        self.assertEqual(self.actions(), [('user.signed_in', 'admin')])

    def test_a_rolled_back_change_leaves_no_entry(self):
        with self.assertRaises(RuntimeError), transaction.atomic():
            update_user(actor=self.admin, user_id=self.rina.pk, changes={'phone': '1'})
            raise RuntimeError
        self.assertEqual(self.actions(), [])

    def test_own_profile_and_password(self):
        self.client.force_login(self.rina)
        data = {'first_name': 'Rina', 'last_name': 'B', 'email': 'rina@example.com'}
        self.client.post(reverse('accounts:profile'), data)
        data = {'old_password': SECRET, 'new_password1': 'Other-text-99', 'new_password2': 'Other-text-99'}
        self.client.post(reverse('accounts:change_password'), data)
        self.assertEqual([name for name, _ in self.actions()][1:], ['user.updated', 'user.password_changed'])
        self.assertEqual(AuditLog.objects.get(action='user.updated').changes(), [('Last name', 'A', 'B')])


class SignInEntryTests(AuditTestCase):
    def sign_in(self, name, password):
        data = {'username': name, 'password': password}
        self.client.post(reverse('accounts:login'), data, headers={'user-agent': 'Browser 1'})

    def test_sign_in_failure_and_sign_out(self):
        self.sign_in('rina', 'wrong')
        self.sign_in(SECRET, 'wrong')  # a password typed in the name field
        self.sign_in('rina', SECRET)
        self.client.post(reverse('accounts:logout'))
        expected = [('sign_in_failed', 'rina'), ('sign_in_failed', 'Unknown account')]
        expected += [('signed_in', 'rina'), ('signed_out', 'rina')]
        self.assertEqual(self.actions(), [(f'user.{name}', label) for name, label in expected])
        entry = AuditLog.objects.get(action='user.signed_in')
        self.assertEqual((entry.ip_address, entry.user_agent), ('127.0.0.1', 'Browser 1'))
        self.assertFalse(AuditLog.objects.filter(record_label__contains=SECRET).exists())

    def test_refused_attempts_do_not_fill_the_log(self):
        for _ in range(8):
            self.sign_in('rina', 'wrong')
        self.assertEqual(AuditLog.objects.count(), 5)


class RoleAndTeamEntryTests(AuditTestCase):
    def test_roles(self):
        role = create_role(actor=self.admin, kind='account', name='Auditor', permissions=['reports.create'])
        values = {'name': 'Auditor', 'description': '', 'scope': 'own'}
        update_role(actor=self.admin, code=role.pk, permissions=['reports.create'], **values)  # changes nothing
        update_role(actor=self.admin, code=role.pk, permissions=['users.manage'], **values)
        delete_role(actor=self.admin, code=role.pk)
        self.assertEqual(self.actions(), [(f'role.{name}', 'Auditor') for name in ('created', 'updated', 'deleted')])
        change = AuditLog.objects.get(action='role.updated').changes()
        self.assertEqual(change, [('Permissions', ['reports.create'], ['users.manage'])])

    def test_teams(self):
        team = teams.create_team(actor=self.admin, team_name='Payments', team_type='software', members=[self.rina])
        leader = Role.objects.get(pk=Role.TEAM_LEADER)
        teams.change_member_role(actor=self.admin, team_id=team.pk, user_id=self.rina.pk, role=leader)
        teams.remove_member(actor=self.admin, team_id=team.pk, user_id=self.rina.pk)
        teams.add_members(actor=self.admin, team_id=team.pk, users=[self.rina], role=leader)
        teams.update_team(actor=self.admin, team_id=team.pk, changes={'team_name': 'Pay', 'team_type': 'software'})
        teams.delete_team(actor=self.admin, team_id=team.pk)
        names = [
            'created',
            'member_added',
            'member_role_changed',
            'member_removed',
            'member_added',
            'updated',
            'deleted',
        ]
        self.assertEqual([action for action, _ in self.actions()], [f'team.{name}' for name in names])
        self.assertIn(('team.member_removed', 'rina in Payments'), self.actions())


class AppendOnlyTests(AuditTestCase):
    def setUp(self):
        self.entry = record(self.rina, 'user.signed_in', self.rina, label='rina')

    def test_the_database_refuses_changes_and_deletion(self):
        for attempt in (
            lambda: AuditLog.objects.update(action='user.created'),
            lambda: AuditLog.objects.update(user=self.admin),
            lambda: AuditLog.objects.update(user=None),
            lambda: AuditLog.objects.update(user=None, user_name=''),
            lambda: AuditLog.objects.all().delete(),
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                attempt()

    def test_the_name_stays_when_the_user_is_deleted(self):
        delete_user(actor=self.admin, user_id=self.rina.pk)
        self.entry.refresh_from_db()
        self.assertEqual((self.entry.user, self.entry.user_name), (None, 'rina'))

    def test_unknown_actions_are_an_error(self):
        with self.assertRaises(ValueError):
            record(self.rina, 'user.singed_in')


class PageTests(AuditTestCase):
    def setUp(self):
        record(self.rina, 'user.signed_out', self.rina, label='rina')
        self.client.force_login(self.admin)

    def labels(self, **filters):
        return [(log.action, log.user_name) for log in self.client.get(LOG, filters).context['logs']]

    def test_filters(self):
        entry = ('user.signed_out', 'rina')
        today = AuditLog.objects.first().created_at.astimezone().date().isoformat()
        for filters, count in (
            ({}, 2),
            ({'search': 'RIN'}, 1),
            ({'action': 'user.signed_out'}, 1),
            ({'start': today, 'end': today}, 2),
            ({'end': '2020-01-01'}, 0),
            ({'start': 'x'}, 0),
        ):
            with self.subTest(filters=filters):
                self.assertEqual(len(self.labels(**filters)), count)
        self.assertEqual(self.labels(search='rina'), [entry])

    def test_only_people_with_the_permission(self):
        self.client.force_login(self.rina)
        self.assertEqual(self.client.get(LOG).status_code, 403)

    def test_text_is_escaped(self):
        record(self.admin, 'user.updated', self.rina, label='<b>x', old={'phone': '<i>1'}, new={'phone': '<i>2'})
        page = self.client.get(LOG).content.decode()
        self.assertNotIn('<b>x', page)
        self.assertNotIn('<i>2', page)
