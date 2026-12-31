from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from threading import Barrier
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.scans import services
from apps.scans.constants import NEXT_STATUS, RUN_SCAN, ScanStatus, StageStatus
from apps.scans.models import Profile, Scan, validate_settings
from apps.scans.overlap import may_share_a_host
from apps.scans.selectors import visible_scans
from apps.scans.services.states import InvalidTransition, move
from apps.settings.models import SystemSetting
from apps.settings.services import site_time
from apps.targets import services as targets
from apps.targets.models import Target
from apps.targets.tests.test_services import TargetTestCase
from core import jobs


class ScanTestCase(TargetTestCase):
    def setUp(self):
        self.profile = Profile.objects.create(name='Find', kind='discovery')
        patcher = mock.patch.object(jobs, 'start_named')
        self.queued = patcher.start()
        self.addCleanup(patcher.stop)

    def approved(self, address='10.0.0.0/24', **details):
        target = self.add(address, **details)
        self.approve(target)
        return self.fresh(target)

    def request(self, target, actor=None, profile=None):
        return services.request_scan(
            actor=actor or self.karim, target_id=target.pk, profile_id=(profile or self.profile).pk
        )

    def running(self, target=None):
        return services.begin_scan(self.request(target or self.approved()).pk)

    def finish(self, scan, *statuses):
        for stage, status in zip(scan.stages.all(), statuses, strict=False):
            services.start_stage(stage)
            services.finish_stage(stage, status)
        return services.finish_scan(scan.pk)


class RequestTests(ScanTestCase):
    def test_request_saves_the_scan_its_stages_and_the_job(self):
        scan = self.request(self.approved(max_requests_per_second=7))
        self.assertEqual(scan.status, 'queued')
        names = list(scan.stages.values_list('name', flat=True))
        self.assertEqual(names, ['scope', 'resolve', 'ports', 'services', 'save'])
        self.assertEqual(
            scan.settings_snapshot,
            {
                'profile': 'Find',
                'kind': 'discovery',
                'ports': 'common',
                'max_requests_per_second': 7,
                'allow_injection_tests': False,
            },
        )
        self.queued.assert_called_once_with(jobs.SCANS, RUN_SCAN, scan_id=scan.pk)
        entry = AuditLog.objects.get(action='scan.requested')
        self.assertEqual((entry.user, entry.new_value['target']), (self.karim, '10.0.0.0/24'))

    def test_only_an_approved_target(self):
        waiting, expired, revoked = self.add(), self.approved('10.1.0.0/24'), self.approved('10.2.0.0/24')
        Target.objects.filter(pk=expired.pk).update(approval_expires_on=timezone.localdate() - timedelta(days=1))
        targets.revoke_target(actor=self.root, target_id=revoked.pk, note='x')
        for target in (waiting, expired, revoked):
            with self.subTest(target=target), self.assertRaisesMessage(ValidationError, 'cannot be scanned'):
                self.request(target)
        self.assertFalse(Scan.objects.exists() or self.queued.called)

    def test_permissions(self):
        scan = self.request(self.approved())
        for person in (self.rina, self.approver):
            with self.assertRaises(PermissionDenied):
                self.request(self.approved(f'10.{person.pk % 200 + 1}.0.0/24'), actor=person)
            with self.assertRaises(PermissionDenied):
                services.request_cancel(actor=person, scan_id=scan.pk)
            self.assertFalse(visible_scans(person).exists())
        self.assertEqual(visible_scans(self.karim).get(), scan)

    def test_the_same_scan_waits_only_once(self):
        target = self.approved()
        first = self.request(target)
        with self.assertRaisesMessage(ValidationError, 'already waiting or running'):
            self.request(target)
        self.request(target, profile=Profile.objects.create(name='Web', kind='web'))
        services.request_cancel(actor=self.karim, scan_id=first.pk)
        self.request(target)

    def test_profile_settings(self):
        validate_settings({'ports': 'all'})
        for value in ([], {'ports': '1-9'}, {'ports': ['all']}, {'speed': 5}):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_settings(value)


class BeginTests(ScanTestCase):
    def test_editing_a_target_does_not_change_a_waiting_scan(self):
        target = self.approved()
        scan = self.request(target)
        self.edit(target, max_requests_per_second=100)
        started = services.begin_scan(scan.pk)
        self.assertEqual(started.settings_snapshot, scan.settings_snapshot)
        self.assertEqual(started.scope_snapshot, scan.scope_snapshot)

    def test_what_was_forbidden_while_waiting_is_respected(self):
        site, office = self.approved('example.com', max_requests_per_second=50), self.approved()
        scan = self.request(site)
        self.assertEqual(scan.scope_snapshot['approved'], ['10.0.0.0/24'])
        targets.add_exclusion(actor=self.karim, target_id=site.pk, address='/admin', reason='x')
        targets.revoke_target(actor=self.root, target_id=office.pk, note='x')
        self.edit(self.fresh(site), max_requests_per_second=5)
        started = services.begin_scan(scan.pk, own=['172.18.0.0/16'])
        started.refresh_from_db()
        self.assertEqual(started.scope_snapshot['approved'], [])
        self.assertEqual([item['value'] for item in started.scope_snapshot['exclusions']], ['/admin'])
        self.assertIn('172.18.0.0/16', started.scope_snapshot['own'])
        self.assertEqual(started.settings_snapshot['max_requests_per_second'], 5)

    def test_every_end_of_an_approval_cancels_the_scans(self):
        def exclusion_removed(target):
            exclusion = targets.add_exclusion(actor=self.karim, target_id=target.pk, address='10.0.0.9', reason='x')
            targets.remove_exclusion(actor=self.karim, target_id=target.pk, exclusion_id=exclusion.pk)

        ends = {
            'revoked': lambda target: targets.revoke_target(actor=self.root, target_id=target.pk, note='x'),
            'scope changed': lambda target: self.edit(target, permission_note='Another reason'),
            'exclusion removed': exclusion_removed,
        }
        target, other = self.approved(), self.request(self.approved('10.9.0.0/24'))
        web = Profile.objects.create(name='Web', kind='web')
        for name, end in ends.items():
            with self.subTest(name):
                running, waiting = self.running(target), self.request(target, profile=web)
                end(self.fresh(target))
                running.refresh_from_db()
                waiting.refresh_from_db()
                self.assertEqual((running.status, waiting.status), ('running', 'cancelled'))
                self.assertTrue(services.is_cancel_requested(running.pk))
                self.assertEqual(services.finish_scan(running.pk).status, 'cancelled')
                self.assertIn('no longer approved', waiting.status_note)
                if name == 'revoked':
                    targets.request_approval(actor=self.karim, target_id=target.pk)
                self.approve(self.fresh(target))
        other.refresh_from_db()
        self.assertEqual(other.status, 'queued')

    def test_approval_is_checked_again_at_the_start(self):
        target = self.approved()
        scan = self.request(target)
        Target.objects.update(approval_expires_on=timezone.localdate() - timedelta(days=1))
        self.assertIsNone(services.begin_scan(scan.pk))
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'cancelled')
        self.assertIsNone(AuditLog.objects.get(action='scan.cancelled').user)

    def test_one_scan_at_a_time_for_each_host(self):
        scan, elsewhere = self.running(), self.request(self.approved('10.0.1.0/24'))
        inside = self.request(self.approved('10.0.0.7'))
        with self.assertRaises(services.NotYet) as wait:
            services.begin_scan(inside.pk)
        self.assertGreater(wait.exception.at, timezone.now())
        self.assertIsNotNone(services.begin_scan(elsewhere.pk))
        self.finish(scan)
        self.assertIsNotNone(services.begin_scan(inside.pk))

    def test_a_scan_starts_once(self):
        scan = self.running()
        self.assertIsNone(services.begin_scan(scan.pk))
        self.finish(scan)
        self.assertIsNone(services.begin_scan(scan.pk))

    def test_scan_times(self):
        SystemSetting.objects.create(key='time_zone', value='Asia/Dhaka')
        target = self.approved()
        scan = self.request(target)
        # Start and end of the scan times, the local time now, and the day and hour on which it may start.
        cases = [
            (22, 6, 21, (4, 22)),
            (22, 6, 6, (4, 22)),
            (9, 17, 8, (4, 9)),
            (9, 17, 17, (5, 9)),
            (22, 6, 23, None),
            (22, 6, 5, None),
            (9, 17, 9, None),
        ]
        for start, end, now, opens in cases:
            Target.objects.update(
                approval_expires_on=date(2027, 12, 31), scan_window_start=time(start), scan_window_end=time(end)
            )
            Scan.objects.update(status='queued', started_at=None)
            local = datetime(2027, 1, 4, now, tzinfo=UTC) - timedelta(hours=6)
            with (
                self.subTest(start=start, now=now),
                mock.patch.object(timezone, 'now', return_value=local),
                site_time(),
            ):
                if opens is None:
                    self.assertIsNotNone(services.begin_scan(scan.pk))
                    continue
                with self.assertRaises(services.NotYet) as wait:
                    services.begin_scan(scan.pk)
                at = timezone.localtime(wait.exception.at)
                self.assertEqual((at.day, at.hour), opens)


class EndTests(ScanTestCase):
    def test_status_follows_from_the_stages(self):
        done, failed, skipped = StageStatus.COMPLETED, StageStatus.FAILED, StageStatus.SKIPPED
        target = self.approved()
        for statuses, expected in (
            ([done] * 5, 'completed'),
            ([done, done, done, done, skipped], 'partial'),
            ([done, done, done, failed], 'partial'),
            ([done, done, failed], 'failed'),  # only the scope and the names, so nothing was found
            ([], 'failed'),
        ):
            with self.subTest(statuses=statuses):
                scan = self.finish(self.running(target), *statuses)
                self.assertEqual(scan.status, expected)
                self.assertEqual(bool(scan.status_note), expected != 'completed')
                self.assertFalse(scan.stages.filter(status__in=('pending', 'running')).exists())
                self.assertEqual(services.finish_scan(scan.pk).finished_at, scan.finished_at)

    def test_cancel(self):
        waiting = self.request(self.approved())
        services.request_cancel(actor=self.karim, scan_id=waiting.pk)
        waiting.refresh_from_db()
        self.assertEqual(waiting.status, 'cancelled')
        with self.assertRaisesMessage(ValidationError, 'already ended'):
            services.request_cancel(actor=self.karim, scan_id=waiting.pk)

        scan = self.running(waiting.target)
        for _ in range(2):
            services.request_cancel(actor=self.karim, scan_id=scan.pk)
        self.assertEqual(AuditLog.objects.filter(action='scan.cancelled', record_id=scan.pk).count(), 1)
        self.assertEqual(self.finish(scan, *[StageStatus.COMPLETED] * 5).status, 'cancelled')

    def test_no_other_change_is_possible(self):
        scan = self.request(self.approved())
        for old in ScanStatus:
            for new in ScanStatus:
                if new not in NEXT_STATUS.get(old, ()):
                    scan.status = old
                    with self.subTest(old=old, new=new), self.assertRaises(InvalidTransition):
                        move(scan, new)
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'queued')


class OverlapTests(ScanTestCase):
    def test_overlap(self):
        def target(value, subdomains=False):
            kind = 'domain' if value[-1].isalpha() else 'cidr'
            return {'kind': kind, 'value': value, 'include_subdomains': subdomains}

        for first, second, expected in (
            (target('10.0.0.0/16'), target('10.0.3.0/24'), True),
            (target('10.0.0.0/24'), target('10.0.1.0/24'), False),
            (target('10.0.0.0/24'), target('2001:db8::/120'), False),
            (target('example.com'), target('example.com'), True),
            (target('example.com', True), target('shop.example.com'), True),
            (target('example.com'), target('shop.example.com', True), False),
            (target('example.com', True), target('myexample.com'), False),
        ):
            with self.subTest(first=first['value'], second=second['value']):
                self.assertEqual(may_share_a_host(first, second), expected)
                self.assertEqual(may_share_a_host(second, first), expected)


class ReserveTests(ScanTestCase):
    def test_a_scan_waits_for_one_that_is_busy_with_an_address_behind_the_domain(self):
        domain = self.running(self.approved('a.example.com'))
        services.reserve_addresses(domain, ['10.0.0.7', '2001:db8::1'])
        for address in ('10.0.0.0/24', '2001:db8::1'):
            with self.subTest(address), self.assertRaises(services.NotYet):
                self.running(self.approved(address))
        self.assertTrue(self.running(self.approved('10.9.0.0/24')))
        other = self.running(self.approved('b.example.com'))
        with self.assertRaises(services.NotYet):
            services.reserve_addresses(other, ['10.0.0.7'])
        other.refresh_from_db()
        self.assertEqual(other.status, 'queued')

    def test_a_cancelled_scan_is_not_queued_again(self):
        self.running()
        scan = self.running(self.approved('a.example.com'))
        services.request_cancel(actor=self.karim, scan_id=scan.pk)
        services.reserve_addresses(scan, ['10.0.0.7'])
        self.assertEqual(services.finish_scan(scan.pk).status, 'cancelled')

    def test_the_builtin_profile_exists(self):
        self.assertTrue(Profile.objects.get(name='Discovery').is_builtin)


class SimultaneousStartTests(TransactionTestCase):
    serialized_rollback = True

    def test_only_one_of_two_overlapping_scans_starts(self):
        user = get_user_model().objects.create_user('root', 'root@example.com', 'x', role_id='super_admin')
        profile = Profile.objects.create(name='Find', kind='discovery')
        scans = []
        for value in ('10.0.0.0/24', '10.0.0.0/16'):
            target = Target.objects.create(kind='cidr', value=value, permission_note='x', approval_status='approved')
            with mock.patch.object(jobs, 'start_named'):
                scans.append(services.request_scan(actor=user, target_id=target.pk, profile_id=profile.pk))
        for _ in range(10):  # a wrong order of locks shows only in some runs
            Scan.objects.update(status='queued', started_at=None)
            self.assertCountEqual(self.begin_together(scans), [True, False])
            self.assertEqual(Scan.objects.filter(status='running').count(), 1)

    def begin_together(self, scans):
        barrier = Barrier(len(scans), timeout=10)

        def begin(scan):
            try:
                barrier.wait()
                return bool(services.begin_scan(scan.pk))
            except services.NotYet:
                return False
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=len(scans)) as pool:
            return list(pool.map(begin, scans))
