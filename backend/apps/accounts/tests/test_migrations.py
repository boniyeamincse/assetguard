from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

BEFORE = [('accounts', '0002_user_profile_picture')]


def migrate(target):
    executor = MigrationExecutor(connection)
    executor.migrate(target)
    return MigrationExecutor(connection).loader.project_state(target).apps


class AccountMigrationTests(TransactionTestCase):
    def setUp(self):
        self.latest = [
            node for node in MigrationExecutor(connection).loader.graph.leaf_nodes() if node[0] == 'accounts'
        ]
        self.OldUser = migrate(BEFORE).get_model('accounts', 'User')
        self.addCleanup(self.restore)

    def restore(self):
        with connection.cursor() as cursor:  # the table may be at any of the versions
            cursor.execute('DELETE FROM accounts_user')
        migrate(self.latest)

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
