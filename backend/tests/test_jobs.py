import asyncio
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection, transaction
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.utils import timezone
from procrastinate import RetryStrategy
from procrastinate.contrib.django import DjangoApp, app
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.assets.models import Asset
from apps.dashboard.models import DailySnapshot
from apps.dashboard.tasks import daily_snapshot
from apps.notifications.models import Notification
from apps.scans.models import Profile
from apps.scans.services import request_scan
from apps.settings.models import SystemSetting
from apps.targets.models import Target
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.tasks import close_and_reopen, remind_before_auto_close
from core import jobs


class JobStructureTests(SimpleTestCase):
    def test_only_core_jobs_uses_the_queue_library(self):
        users = {
            path.relative_to(settings.BASE_DIR).as_posix()
            for path in Path(settings.BASE_DIR).rglob('*.py')
            if re.search(r'^\s*(from|import) procrastinate', path.read_text(), re.MULTILINE)
        }
        self.assertEqual(users, {'core/jobs.py', 'tests/test_jobs.py'})

    def test_scheduled_jobs(self):
        found = {(task.task.name, task.task.queue) for task in app.periodic_registry.periodic_tasks.values()}
        self.assertEqual(
            found,
            {
                ('apps.dashboard.tasks.daily_snapshot', jobs.MAINTENANCE),
                ('apps.scans.tasks.continue_stopped_scans', jobs.MAINTENANCE),
                ('apps.vulnerabilities.tasks.close_and_reopen', jobs.MAINTENANCE),
                ('apps.vulnerabilities.tasks.remind_before_auto_close', jobs.MAINTENANCE),
            },
        )


class QueueTests(TransactionTestCase):
    """Real workers on the test database. Each uses its own app, so nothing stays registered."""

    serialized_rollback = True  # keeps the roles made by migrations

    def setUp(self):
        self.ran = []
        self.addCleanup(self.empty_queue)

    def empty_queue(self):
        with connection.cursor() as cursor:
            cursor.execute('TRUNCATE procrastinate_jobs, procrastinate_periodic_defers, procrastinate_workers CASCADE')

    def new_app(self, connector=None):
        return DjangoApp(
            connector=connector or app.connector.get_worker_connector(), worker_defaults=app.worker_defaults
        )

    def work(self, *apps, seconds=None):
        async def one(worker_app):
            async with worker_app.open_async():
                await worker_app.run_worker_async(
                    wait=seconds is not None,
                    install_signal_handlers=False,
                    # A job queued before the worker listens is found by polling.
                    fetch_job_polling_interval=0.2,
                )

        async def everyone():
            workers = [asyncio.create_task(one(worker_app)) for worker_app in apps]
            done, running = await asyncio.wait(workers, timeout=seconds)
            for worker in running:
                worker.cancel()
            await asyncio.gather(*running, return_exceptions=True)
            for worker in done:
                worker.result()

        asyncio.run(everyone())

    def test_job_is_queued_with_its_transaction(self):
        web, worker = self.new_app(app.connector), self.new_app()
        for each in (web, worker):
            with mock.patch.object(jobs, 'app', each):
                task = jobs.job(jobs.SCANS, name='example')(lambda number: self.ran.append(number))
            if each is web:
                queued = task
        with self.assertRaises(ZeroDivisionError), transaction.atomic():
            jobs.start(queued, number=1)
            raise ZeroDivisionError
        self.assertFalse(ProcrastinateJob.objects.exists())
        with transaction.atomic():
            jobs.start(queued, number=2)
        self.assertEqual(ProcrastinateJob.objects.get().queue_name, jobs.SCANS)
        self.work(worker)
        self.assertEqual(self.ran, [2])
        self.assertFalse(ProcrastinateJob.objects.exists(), 'finished jobs are removed')

    def test_failed_job_is_kept(self):
        worker = self.new_app()
        with mock.patch.object(jobs, 'app', worker):
            jobs.job(jobs.SCANS, name='example')(lambda: 1 / 0)
        self.new_app(app.connector).configure_task('example', queue=jobs.SCANS, allow_unknown=True).defer()
        with self.assertLogs('procrastinate', 'ERROR'):
            self.work(worker)
        self.assertEqual(ProcrastinateJob.objects.get().status, 'failed')

    def test_super_admins_are_told_when_a_job_finally_fails(self):
        create = get_user_model().objects.create_user
        root = create('root', 'root@example.com', 'x', is_superuser=True, is_staff=True)
        admin = create('admin', 'admin@example.com', 'x', role_id='super_admin')
        create('left', 'left@example.com', 'x', role_id='super_admin', is_active=False)
        create('dev', 'dev@example.com', 'x', role_id='software_team')

        def run(retry=None):
            worker = self.new_app()
            with mock.patch.object(jobs, 'app', worker):
                jobs.job(jobs.SCANS, name='apps.example.tasks.find_hosts', retry=retry)(self.fail_with_secret)
            queue = self.new_app(app.connector)
            queue.configure_task('apps.example.tasks.find_hosts', queue=jobs.SCANS, allow_unknown=True).defer()
            with self.assertLogs('procrastinate'):
                self.work(worker)

        run(retry=RetryStrategy(max_attempts=2, wait=60))
        self.assertFalse(Notification.objects.exists(), 'it will be tried again')

        run()
        run()
        notices = Notification.objects.order_by('recipient__username')
        self.assertEqual([notice.recipient for notice in notices], [admin, root], 'one unread message each')
        for notice in notices:
            self.assertEqual(notice.title, 'Background job failed: find hosts')
            self.assertNotIn('hunter2', notice.message)
        self.assertEqual(notices[0].action_url, '', 'the page needs access to Django admin')
        self.client.force_login(root)
        self.assertContains(self.client.get(notices[1].action_url), 'find_hosts')

        Notification.objects.update(is_read=True)
        run()
        self.assertEqual(Notification.objects.count(), 4)

    def test_error_while_telling_keeps_the_job_failed(self):
        worker = self.new_app()
        with mock.patch.object(jobs, 'app', worker):
            jobs.job(jobs.SCANS, name='example')(self.fail_with_secret)
        self.new_app(app.connector).configure_task('example', queue=jobs.SCANS, allow_unknown=True).defer()
        with (
            mock.patch('apps.notifications.services.active_super_admins', side_effect=ValueError),
            self.assertLogs(level='ERROR'),
        ):
            self.work(worker)
        self.assertEqual(ProcrastinateJob.objects.get().status, 'failed')

    def test_a_requested_scan_reaches_the_scanner(self):
        user = get_user_model().objects.create_user('root', 'root@example.com', 'x', role_id='super_admin')
        profile = Profile.objects.create(name='Find', kind='discovery')
        target = Target.objects.create(kind='ip', value='192.0.2.1', permission_note='Test', approval_status='approved')
        scan = request_scan(actor=user, target_id=target.pk, profile_id=profile.pk)
        self.assertEqual(ProcrastinateJob.objects.get().queue_name, jobs.SCANS)
        with app.replace_connector(app.connector.get_worker_connector()) as worker:
            worker.run_worker(queues=[jobs.SCANS], wait=False, install_signal_handlers=False)
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'failed')
        self.assertIn('is not installed', scan.stages.get(name='ports').error_summary)  # tests have no tools

    @staticmethod
    def fail_with_secret():
        raise RuntimeError('password hunter2')

    def test_periodic_job_runs_once_with_two_workers(self):
        workers = [self.new_app(), self.new_app()]
        for worker in workers:
            with mock.patch.object(jobs, 'app', worker):
                # Once a year, a moment ago, so that no second run falls inside the test.
                now = datetime.now(UTC)
                jobs.periodic(f'{now.minute} {now.hour} {now.day} {now.month} *', name='example')(
                    lambda: self.ran.append(1)
                )
        self.work(*workers, seconds=2)
        self.assertEqual(self.ran, [1])


class MaintenanceTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user('dev', 'dev@example.com', 'x', role_id='software_team')
        self.item = Vulnerability.objects.create(
            asset=Asset.objects.create(asset_name='a', asset_type='api'),
            title='t',
            description='d',
            bug_type='xss',
            severity='high',
            assigned_to=user,
            status='waiting_for_auto_close',
            auto_close_at=timezone.now() + timedelta(hours=23),
        )
        self.reminders = Notification.objects.filter(notification_type='auto_close_reminder')

    def zone(self, name):
        SystemSetting.objects.update_or_create(key='time_zone', defaults={'value': name})

    def test_reminder_is_sent_once_for_each_waiting_period(self):
        remind_before_auto_close()
        self.reminders.update(is_deleted=True, is_read=True)
        remind_before_auto_close()
        call_command('send_auto_close_reminders', verbosity=0)
        self.assertEqual(self.reminders.count(), 1)

        # Reopened, fixed again and waiting for a second time.
        later = timezone.now() + timedelta(days=12)
        Vulnerability.objects.update(auto_close_at=later + timedelta(hours=23))
        with mock.patch.object(timezone, 'now', return_value=later):
            remind_before_auto_close()
        self.assertEqual(self.reminders.count(), 2)

    def test_reminder_is_sent_only_on_the_last_day(self):
        now = timezone.now()
        for due in (now + timedelta(hours=25), now - timedelta(minutes=1)):
            Vulnerability.objects.update(auto_close_at=due)
            remind_before_auto_close()
        Vulnerability.objects.update(auto_close_at=now + timedelta(hours=1), status='reopened')
        remind_before_auto_close()
        self.assertFalse(self.reminders.exists())

    def test_reminder_shows_local_time(self):
        self.zone('Asia/Dhaka')
        now = datetime(2027, 1, 4, 20, 0, tzinfo=UTC)
        Vulnerability.objects.update(auto_close_at=datetime(2027, 1, 5, 19, 30, tzinfo=UTC))
        with mock.patch.object(timezone, 'now', return_value=now):
            remind_before_auto_close()
        self.assertIn('6 January 2027 at 01:30', self.reminders.get().message)

    def test_closing_twice_has_one_effect(self):
        Vulnerability.objects.update(auto_close_at=timezone.now() - timedelta(minutes=1))
        close_and_reopen()
        close_and_reopen()
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'auto_closed')
        self.assertEqual(self.item.status_history.count(), 1)

    def test_risk_expires_on_the_local_date(self):
        Vulnerability.objects.update(status='risk_accepted', risk_accepted_until='2027-01-05')
        now = datetime(2027, 1, 4, 20, 0, tzinfo=UTC)  # already 5 January in Dhaka
        for zone, status in (('America/New_York', 'risk_accepted'), ('Asia/Dhaka', 'reopened')):
            self.zone(zone)
            with mock.patch.object(timezone, 'now', return_value=now):
                close_and_reopen()
            self.item.refresh_from_db()
            self.assertEqual(self.item.status, status)

    def test_snapshot_is_taken_just_before_local_midnight(self):
        self.zone('Asia/Kathmandu')  # 5:45 ahead of UTC
        for hour, minute, dates in (
            (17, 55, []),
            (18, 10, ['2027-01-04']),
            (18, 11, ['2027-01-04']),
            (18, 25, ['2027-01-04']),
        ):
            with (
                self.subTest(hour=hour, minute=minute),
                mock.patch.object(timezone, 'now', return_value=datetime(2027, 1, 4, hour, minute, tzinfo=UTC)),
            ):
                daily_snapshot()
                found = DailySnapshot.objects.filter(team=None, severity='high').values_list('date', flat=True)
                self.assertEqual([str(date) for date in found], dates)
