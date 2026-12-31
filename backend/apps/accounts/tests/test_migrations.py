from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


def migrate(target):
    executor = MigrationExecutor(connection)
    executor.migrate(target)
    return MigrationExecutor(connection).loader.project_state(target).apps


class MigrationTestCase(TransactionTestCase):
    serialized_rollback = True  # keeps the built-in roles

    before = None

    def setUp(self):
        self.latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
        self.old = migrate(self.before)
        self.addCleanup(self.restore)

    def restore(self):
        with connection.cursor() as cursor:  # the table may be at any of the versions
            cursor.execute('DELETE FROM accounts_user')
        migrate(self.latest)


class AccountMigrationTests(MigrationTestCase):
    before = [('accounts', '0002_user_profile_picture')]

    def setUp(self):
        super().setUp()
        self.OldUser = self.old.get_model('accounts', 'User')

    def create(self, username, **fields):
        return self.OldUser.objects.create(username=username, **{'email': f'{username}@example.com', **fields})

    def test_inactive_status_becomes_inactive_account(self):
        self.create('admin', role='super_admin')
        self.create('left', status='inactive')
        self.create('blocked', is_active=False)
        user_model = migrate(self.latest).get_model('accounts', 'User')
        self.assertEqual(
            dict(user_model.objects.values_list('username', 'is_active')),
            {'admin': True, 'left': False, 'blocked': False},
        )

    def test_stops_with_a_list_of_duplicate_emails(self):
        self.create('one', email='same@example.com')
        self.create('two', email='SAME@example.com')
        with self.assertRaisesMessage(RuntimeError, 'same@example.com: one, two'):
            migrate(self.latest)
        self.assertEqual(self.OldUser.objects.filter(email='SAME@example.com').count(), 1)

    def test_stops_rather_than_locking_everyone_out(self):
        self.create('admin', role='super_admin', status='inactive')
        with self.assertRaisesMessage(RuntimeError, 'no active Super Admin'):
            migrate(self.latest)


class RoleMigrationTests(MigrationTestCase):
    before = [('accounts', '0006_user_must_change_password'), ('teams', '0001_initial')]

    def restore(self):
        with connection.cursor() as cursor:
            for table in ('teams_membership', 'teams_team_members', 'teams_team'):
                if table in connection.introspection.table_names(cursor):
                    cursor.execute(f'DELETE FROM {table}')  # noqa: S608 (fixed names)
        super().restore()

    def test_users_keep_their_roles_and_teams(self):
        old_user = self.old.get_model('accounts', 'User')
        users = [
            old_user.objects.create(username=name, email=f'{name}@example.com', role=role)
            for name, role in (('rina', 'project_owner'), ('karim', 'security_team'), ('odd', 'unknown'))
        ]
        self.old.get_model('teams', 'Team').objects.create(team_name='Payments').members.set(users[:2])

        new = migrate(self.latest)
        roles = dict(new.get_model('accounts', 'User').objects.values_list('username', 'role_id'))
        self.assertEqual(roles, {'rina': 'project_owner', 'karim': 'security_team', 'odd': 'software_team'})
        members = new.get_model('teams', 'Membership').objects.values_list('user__username', 'role_id', 'joined_at')
        self.assertCountEqual(members, [('rina', 'team_member', None), ('karim', 'team_member', None)])

        back = migrate(self.before)
        self.assertEqual(back.get_model('teams', 'Team').objects.get().members.count(), 2)
        self.assertEqual(back.get_model('accounts', 'User').objects.get(username='rina').role, 'project_owner')
