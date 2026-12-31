from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset
from apps.notifications.models import Notification
from apps.vulnerabilities.models import Vulnerability


class WorkflowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user('admin', 'admin@example.com', 'x', role_id='super_admin')
        self.developer = User.objects.create_user('dev', 'dev@example.com', 'x', role_id='software_team')
        asset = Asset.objects.create(asset_name='a', asset_type='api')
        self.vulnerability = Vulnerability.objects.create(
            asset=asset, title='t', description='d', bug_type='xss', severity='high', reported_by=self.admin
        )
        self.client.force_login(self.admin)

    def post(self, name, **data):
        response = self.client.post(reverse(f'vulnerabilities:{name}', args=[self.vulnerability.pk]), data)
        self.assertRedirects(response, reverse('vulnerabilities:vulnerability_detail', args=[self.vulnerability.pk]))
        self.vulnerability.refresh_from_db()

    def history(self):
        return list(self.vulnerability.status_history.order_by('pk').values_list('old_status', 'new_status'))

    def test_full_cycle_records_real_previous_status(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.post('vulnerability_assign', assigned_to=self.developer.pk)
        with self.captureOnCommitCallbacks(execute=True) as repeated:
            self.post('vulnerability_assign', assigned_to=self.developer.pk)
        self.assertEqual(repeated, [])
        self.post('mark_in_progress')
        self.post('vulnerability_update_status', status='fixed')
        self.assertIsNotNone(self.vulnerability.fixed_at)
        self.post('vulnerability_update_status', status='ready_for_retest')
        self.post('vulnerability_update_status', status='retesting')
        self.post('vulnerability_retest', result='failed', note='still present')
        self.post('mark_in_progress')
        self.post('resolve_bug', retest='1')
        self.post('vulnerability_update_status', status='retesting')
        self.post('vulnerability_retest', result='passed')
        self.assertIsNone(self.vulnerability.closed_at)
        self.post('vulnerability_close')
        self.post('vulnerability_reopen', reason='regression')
        self.assertEqual(
            self.history(),
            [
                ('new', 'assigned'),
                ('assigned', 'in_progress'),
                ('in_progress', 'fixed'),
                ('fixed', 'ready_for_retest'),
                ('ready_for_retest', 'retesting'),
                ('retesting', 'reopened'),
                ('reopened', 'in_progress'),
                ('in_progress', 'fixed'),
                ('fixed', 'ready_for_retest'),
                ('ready_for_retest', 'retesting'),
                ('retesting', 'verified_fixed'),
                ('verified_fixed', 'closed'),
                ('closed', 'reopened'),
            ],
        )
        self.assertEqual(self.vulnerability.retest_results.count(), 2)
        self.assertTrue(
            Notification.objects.filter(recipient=self.developer, notification_type='bug_assigned').exists()
        )

    def test_assign_without_target_changes_nothing(self):
        self.post('vulnerability_assign')
        self.assertEqual(self.vulnerability.status, 'new')
        self.assertEqual(self.history(), [])

    def test_resolved_vulnerability_closes_only_when_due(self):
        self.post('vulnerability_assign', assigned_to=self.developer.pk)
        self.post('mark_in_progress')
        self.post('resolve_bug', resolution_note='patched')
        self.assertEqual(self.history()[-2:], [('in_progress', 'fixed'), ('fixed', 'waiting_for_auto_close')])
        self.assertEqual(self.vulnerability.status, 'waiting_for_auto_close')
        call_command('auto_close_bugs', verbosity=0)
        self.vulnerability.refresh_from_db()
        self.assertEqual(self.vulnerability.status, 'waiting_for_auto_close')

        Vulnerability.objects.update(auto_close_at=timezone.now() - timedelta(minutes=1))
        call_command('auto_close_bugs', verbosity=0)
        self.vulnerability.refresh_from_db()
        self.assertEqual(self.vulnerability.status, 'auto_closed')

        self.assertIsNone(self.vulnerability.status_history.latest('pk').changed_by)
        self.post('reopen_bug', reason='regression')
        self.assertEqual(self.vulnerability.status, 'reopened')
        self.assertFalse(self.vulnerability.is_auto_closed)

    def test_invalid_requests_leave_status_and_history_unchanged(self):
        for target in ('unknown', 'closed', 'new', 'assigned', 'rejected', 'risk_accepted'):
            self.post('vulnerability_update_status', status=target)
        self.post('resolve_bug')
        self.post('vulnerability_retest', result='passed')
        self.assertEqual(self.vulnerability.status, 'new')
        self.assertEqual(self.history(), [])
        self.assertFalse(self.vulnerability.retest_results.exists())

    def test_reassignment_preserves_status_history(self):
        self.post('vulnerability_assign', assigned_to=self.developer.pk)
        self.post('vulnerability_assign', assigned_to=self.admin.pk)
        self.assertEqual(self.vulnerability.assigned_to, self.admin)
        self.assertEqual(self.history(), [('new', 'assigned')])
