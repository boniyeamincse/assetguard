from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from apps.assets.models import Asset
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services import workflow

# Independent copy of the product table so a new edge needs explicit test coverage.
ALLOWED = {
    'new': 'triaged assigned rejected risk_accepted',
    'triaged': 'assigned rejected risk_accepted',
    'assigned': 'in_progress triaged rejected risk_accepted',
    'in_progress': 'assigned fixed rejected risk_accepted',
    'fixed': 'ready_for_retest in_progress waiting_for_auto_close',
    'ready_for_retest': 'retesting in_progress',
    'retesting': 'verified_fixed reopened ready_for_retest',
    'verified_fixed': 'closed reopened',
    'waiting_for_auto_close': 'auto_closed reopened',
    'reopened': 'assigned in_progress rejected risk_accepted',
    'closed': 'reopened',
    'auto_closed': 'reopened',
    'rejected': 'reopened',
    'risk_accepted': 'reopened',
}


def fixture():
    actor = get_user_model().objects.create_user('admin', 'admin@example.com', role_id='super_admin')
    item = Vulnerability.objects.create(
        asset=Asset.objects.create(asset_name='a', asset_type='api'), title='t', severity='high', bug_type='xss'
    )
    return actor, item


class TransitionTests(TestCase):
    def setUp(self):
        self.actor, self.item = fixture()

    def test_all_status_pairs(self):
        self.assertEqual(set(ALLOWED), set(dict(Vulnerability.STATUS_CHOICES)))
        for old, allowed in ALLOWED.items():
            for new in [*ALLOWED, 'unknown']:
                with self.subTest(old=old, new=new):
                    Vulnerability.objects.update(status=old, auto_close_at=timezone.now())
                    actor = None if new == 'auto_closed' else self.actor
                    options = {}
                    if new == 'assigned':
                        options['user'] = self.actor
                    if new == 'risk_accepted':
                        options['until'] = timezone.localdate() + timedelta(days=1)
                    before = self.item.status_history.count()
                    if new in allowed.split():
                        workflow.transition(self.item.pk, new, actor, reason='change', **options)
                        history = self.item.status_history.latest('pk')
                        self.assertEqual(
                            (history.old_status, history.new_status, history.changed_by, history.note),
                            (old, new, actor, 'change'),
                        )
                        self.assertEqual(self.item.status_history.count(), before + 1)
                    else:
                        with self.assertRaises(ValidationError):
                            workflow.transition(self.item.pk, new, actor, reason='change', **options)
                        self.assertEqual(self.item.status_history.count(), before)
                    self.item.refresh_from_db()
                    self.assertEqual(self.item.status, new if new in allowed.split() else old)

    def test_reasons_are_required(self):
        for old, new in [('new', 'rejected'), ('new', 'risk_accepted'), ('closed', 'reopened')]:
            Vulnerability.objects.update(status=old)
            with self.assertRaises(ValidationError):
                workflow.transition(self.item.pk, new, self.actor, reason='  ')
        self.assertFalse(self.item.status_history.exists())

    def test_risk_expiry_and_review(self):
        today = timezone.localdate()
        for date in [None, today, today + timedelta(days=367)]:
            with self.assertRaises(ValidationError):
                workflow.transition(self.item.pk, 'risk_accepted', self.actor, reason='review', until=date)
        workflow.transition(self.item.pk, 'risk_accepted', self.actor, reason='review', until=today + timedelta(days=1))
        self.assertEqual(workflow.reopen_expired_risks(), 0)
        Vulnerability.objects.update(risk_accepted_until=today)
        self.assertEqual(workflow.reopen_expired_risks(), 1)
        self.assertEqual(workflow.reopen_expired_risks(), 0)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'reopened')
        self.assertIsNone(self.item.risk_accepted_until)
        self.assertIsNone(self.item.status_history.latest('pk').changed_by)

    def test_scanner_records_need_verification(self):
        Vulnerability.objects.update(source='scanner', status='fixed')
        with self.assertRaises(ValidationError):
            workflow.transition(self.item.pk, 'waiting_for_auto_close', self.actor)
        workflow.transition(self.item.pk, 'in_progress', self.actor)
        workflow.resolve(self.item.pk, self.actor)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'ready_for_retest')
        workflow.transition(self.item.pk, 'retesting', self.actor)
        with self.assertRaises(ValidationError):
            workflow.transition(self.item.pk, 'verified_fixed', self.actor)
        workflow.record_retest(self.item.pk, self.actor, 'passed', '')
        self.assertEqual(self.item.status_history.latest('pk').new_status, 'verified_fixed')

    def test_invalid_retest_records_nothing(self):
        Vulnerability.objects.update(status='retesting')
        for result in ['unknown', 'failed']:
            with self.assertRaises(ValidationError):
                workflow.record_retest(self.item.pk, self.actor, result, '')
        self.assertFalse(self.item.retest_results.exists())
        self.assertFalse(self.item.status_history.exists())
        workflow.record_retest(self.item.pk, self.actor, 'partially_fixed', 'one issue remains')
        self.assertEqual(self.item.status_history.get().new_status, 'ready_for_retest')

    def test_auto_close_requires_due_date_and_system(self):
        Vulnerability.objects.update(status='fixed')
        before = timezone.now()
        waiting = workflow.transition(self.item.pk, 'waiting_for_auto_close', self.actor)
        self.assertGreaterEqual(waiting.auto_close_at, before + timedelta(days=10))
        self.assertLessEqual(waiting.auto_close_at, timezone.now() + timedelta(days=10))
        with self.assertRaises(ValidationError):
            workflow.transition(self.item.pk, 'auto_closed', None)
        Vulnerability.objects.update(auto_close_at=before)
        with self.assertRaises(ValidationError):
            workflow.transition(self.item.pk, 'auto_closed', self.actor)


class StatusMigrationTests(TransactionTestCase):
    serialized_rollback = True

    def test_only_unrecognized_statuses_change(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        before = [
            ('vulnerabilities', '0003_vulnerability_auto_close_at_and_more'),
            ('assets', '0002_asset_domain_asset_request_id'),
        ]
        executor.migrate(before)
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        apps = executor.loader.project_state(before).apps
        asset = apps.get_model('assets', 'Asset').objects.create(asset_name='a', asset_type='api')
        records = apps.get_model('vulnerabilities', 'Vulnerability')
        for code, status in [('a', 'unrecognized'), ('b', 'closed'), ('c', '')]:
            records.objects.create(asset=asset, vulnerability_code=code, status=status)
        MigrationExecutor(connection).migrate(latest)
        self.assertEqual(
            dict(Vulnerability.objects.values_list('vulnerability_code', 'status')),
            {'a': 'triaged', 'b': 'closed', 'c': 'triaged'},
        )
        for code, old in [('a', 'unrecognized'), ('c', '')]:
            item = Vulnerability.objects.get(vulnerability_code=code)
            entry = item.status_history.get()
            self.assertEqual((entry.old_status, entry.new_status, entry.changed_by), (old, 'triaged', None))
            self.assertEqual(item.source, 'manual')
        self.assertFalse(Vulnerability.objects.get(vulnerability_code='b').status_history.exists())


class ConcurrentTransitionTests(TransactionTestCase):
    serialized_rollback = True

    def test_only_one_conflicting_change_wins(self):
        actor, item = fixture()
        barrier = Barrier(2, timeout=10)

        def change(target):
            try:
                user = get_user_model().objects.get(pk=actor.pk)
                barrier.wait()
                workflow.transition(
                    item.pk, target, user, reason='review', until=timezone.localdate() + timedelta(days=1)
                )
            except ValidationError:
                return None
            finally:
                connections.close_all()
            return target

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(change, ['rejected', 'risk_accepted']))
        item.refresh_from_db()
        self.assertIn(item.status, ('rejected', 'risk_accepted'))
        self.assertCountEqual(results, [None, item.status])
        self.assertEqual(list(item.status_history.values_list('old_status', 'new_status')), [('new', item.status)])
