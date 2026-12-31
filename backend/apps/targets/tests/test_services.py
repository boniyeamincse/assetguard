from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditLog
from apps.targets import services
from apps.targets.models import Target
from apps.targets.selectors import search_targets
from apps.targets.services.importing import MAX_BYTES, MAX_ROWS


class TargetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        approver = Role.objects.create(
            code='approver',
            name='Approver',
            scope='all',
            permissions=['targets.view', 'targets.add', 'targets.approve'],
        )
        roles = {'root': 'super_admin', 'karim': 'security_team', 'rina': 'software_team', 'approver': approver.pk}
        for name, role in roles.items():
            setattr(cls, name, get_user_model().objects.create_user(name, f'{name}@example.com', 'x', role_id=role))

    def add(self, address='10.0.0.0/24', actor=None, **details):
        return services.create_target(
            actor=actor or self.karim, address=address, permission_note='Our network', **details
        )

    def approve(self, target, actor=None, **details):
        details.setdefault('seen', target.version)
        return services.approve_target(actor=actor or self.root, target_id=target.pk, **details)

    def edit(self, target, actor=None, **changes):
        values = {'address': target.value, 'permission_note': target.permission_note, **changes}
        return services.update_target(actor=actor or self.karim, target_id=target.pk, **values)

    def fresh(self, target):
        return Target.objects.get(pk=target.pk)


class SavingTests(TargetTestCase):
    def test_equal_addresses_are_one_target(self):
        self.add('10.0.0.7/24')
        with self.assertRaisesMessage(ValidationError, 'already in the list'):
            self.add('10.0.0.0/255.255.255.0')
        self.assertEqual(Target.objects.get().value, '10.0.0.0/24')

    def test_the_same_address_saved_at_the_same_time(self):
        self.add()
        with patch.object(Target, 'full_clean'), self.assertRaisesMessage(ValidationError, 'someone else'):
            self.add()

    def test_only_a_domain_has_domain_options(self):
        for option in ('include_subdomains', 'include_resolved_ips'):
            self.add(f'{option.replace("_", "-")}.example.com', **{option: True})
            with self.assertRaisesMessage(ValidationError, 'only for a domain'):
                self.add(**{option: True})
        with self.assertRaises(IntegrityError), transaction.atomic():
            Target.objects.create(kind='ip', value='10.0.0.1', permission_note='x', include_subdomains=True)

    def test_limits(self):
        for wrong in (
            {'max_requests_per_second': 0},
            {'max_requests_per_second': 101},
            {'scan_window_start': '22:00'},
            {'scan_window_end': '05:00'},
            {'scan_window_start': '05:00', 'scan_window_end': '05:00'},
        ):
            with self.subTest(**wrong), self.assertRaises(ValidationError):
                self.add(**wrong)
        self.add(max_requests_per_second=100, scan_window_start='22:00', scan_window_end='05:00')

    def test_a_reason_is_required(self):
        with self.assertRaises(ValidationError):
            services.create_target(actor=self.karim, address='10.0.0.1', permission_note='')

    def test_who_may_add(self):
        with self.assertRaises(PermissionDenied):
            self.add(actor=self.rina)


class ApprovalTests(TargetTestCase):
    def test_approve(self):
        target = self.approve(self.add(), expires_on=timezone.localdate())
        self.assertTrue(target.is_approved)
        self.assertEqual((target.approved_by, target.approved_at is None), (self.root, False))
        entry = AuditLog.objects.get(action='target.approved')
        self.assertEqual((entry.user, entry.old_value), (self.root, {'approval_status': 'pending'}))
        self.assertEqual(entry.new_value['approval_status'], 'approved')

    def test_security_cannot_decide(self):
        target = self.add(actor=self.root)
        calls = [
            lambda: self.approve(target, self.karim),
            lambda: services.reject_target(actor=self.karim, target_id=target.pk, note='x'),
            lambda: services.revoke_target(actor=self.karim, target_id=target.pk, note='x'),
        ]
        for call in calls:
            with self.assertRaises(PermissionDenied):
                call()
        self.assertEqual(self.fresh(target).approval_status, 'pending')

    def test_own_target_needs_written_confirmation(self):
        """ACC-5a."""
        target = self.add(actor=self.root)
        for note in ('', '   '):
            with self.assertRaisesMessage(ValidationError, 'Confirm in writing'):
                self.approve(target, note=note)
        self.assertEqual(self.approve(target, note='We own it').decision_note, 'We own it')

    def test_changing_the_scope_of_another_persons_target_makes_it_ones_own(self):
        target = self.edit(self.add(), self.root, address='10.0.0.0/23')
        with self.assertRaisesMessage(ValidationError, 'Confirm in writing'):
            self.approve(target)

    def test_only_a_super_admin_may_approve_their_own(self):
        target = self.add(actor=self.approver)
        with self.assertRaises(PermissionDenied):
            self.approve(target, self.approver, note='We own it')
        self.assertTrue(self.approve(self.add('10.1.0.0/24'), self.approver).is_approved)

    def test_a_target_that_changed_meanwhile_is_not_approved(self):
        target = self.add()
        seen = target.version
        self.edit(target, address='10.0.0.0/16')
        with self.assertRaisesMessage(ValidationError, 'changed after you opened it'):
            self.approve(target, seen=seen)

    def test_decisions_only_from_the_right_status(self):
        target = self.approve(self.add())
        with self.assertRaises(ValidationError):
            self.approve(target)
        with self.assertRaises(ValidationError):
            services.reject_target(actor=self.root, target_id=target.pk, note='x')
        with self.assertRaises(ValidationError):
            services.request_approval(actor=self.karim, target_id=target.pk)
        services.revoke_target(actor=self.root, target_id=target.pk, note='Sold')
        with self.assertRaises(ValidationError):
            services.revoke_target(actor=self.root, target_id=target.pk, note='x')
        self.assertFalse(self.fresh(target).is_approved)

    def test_refusing_needs_a_reason(self):
        target = self.add()
        with self.assertRaises(ValidationError):
            services.reject_target(actor=self.root, target_id=target.pk, note=' ')

    def test_approval_ends_after_its_last_day(self):
        target = self.add()
        today = timezone.localdate()
        with self.assertRaises(ValidationError):
            self.approve(target, expires_on=today - timedelta(days=1))
        self.approve(target, expires_on=today)
        self.assertIn(target, Target.objects.approved())
        Target.objects.update(approval_expires_on=today - timedelta(days=1))
        target = self.fresh(target)
        self.assertFalse(target.is_approved)
        self.assertNotIn(target, Target.objects.approved())
        self.assertEqual(list(search_targets(self.root, status='expired')), [target])
        self.assertFalse(search_targets(self.root, status='approved'))
        target = services.request_approval(actor=self.karim, target_id=target.pk)
        self.assertEqual((target.approval_status, target.approval_expires_on), ('pending', None))


class ScopeChangeTests(TargetTestCase):
    def test_what_needs_a_new_approval(self):
        for number, (change, status) in enumerate(
            [
                ({'address': 'other.example.com'}, 'pending'),
                ({'include_subdomains': True}, 'pending'),
                ({'include_resolved_ips': True}, 'pending'),
                ({'allow_injection_tests': True}, 'pending'),
                ({'permission_note': 'Another reason'}, 'pending'),
                ({'max_requests_per_second': 5}, 'approved'),
                ({'scan_window_start': '22:00', 'scan_window_end': '05:00'}, 'approved'),
                ({}, 'approved'),
                ({'address': 'N8.EXAMPLE.com.'}, 'approved'),
            ]
        ):
            with self.subTest(**change):
                target = self.edit(self.approve(self.add(f'n{number}.example.com')), **change)
                target = self.fresh(target)
                self.assertEqual(target.approval_status, status)
                self.assertEqual(target.approved_by is None, status == 'pending')

    def test_saving_without_a_change_is_not_logged(self):
        self.edit(self.add())
        self.assertFalse(AuditLog.objects.filter(action='target.updated').exists())

    def test_exclusions(self):
        target = self.approve(self.add())
        exclusion = services.add_exclusion(
            actor=self.karim, target_id=target.pk, address='10.0.0.9/32', reason='Printer'
        )
        self.assertEqual((exclusion.kind, exclusion.value), ('ip', '10.0.0.9'))
        self.assertTrue(self.fresh(target).is_approved)
        services.remove_exclusion(actor=self.karim, target_id=target.pk, exclusion_id=exclusion.pk)
        self.assertEqual(self.fresh(target).approval_status, 'pending')
        self.assertEqual(AuditLog.objects.filter(action__startswith='target.exclusion').count(), 2)

    def test_exclusions_that_make_no_sense(self):
        network, domain = self.add(), self.add('example.com')
        for target, address in [
            (network, '10.0.1.1'),
            (network, '2001:db8::1'),
            (network, '10.0.0.0/24'),
            (network, '10.0.0.0/8'),
            (network, 'mail.example.com'),
            (domain, 'example.com'),
            (domain, 'example.org'),
            (domain, 'notexample.com'),
            (domain, ' '),
        ]:
            with self.subTest(address=address), self.assertRaises(ValidationError):
                services.add_exclusion(actor=self.karim, target_id=target.pk, address=address, reason='x')
        for target, address in [
            (network, '/admin'),
            (domain, 'Mail.example.com.'),
            (domain, '192.0.2.1'),
            (domain, '/a'),
        ]:
            services.add_exclusion(actor=self.karim, target_id=target.pk, address=address, reason='x')
        with self.assertRaisesMessage(ValidationError, 'already excluded'):
            services.add_exclusion(actor=self.karim, target_id=domain.pk, address='mail.example.com', reason='x')


class ImportTests(TargetTestCase):
    def load(self, text, actor=None):
        data = text if isinstance(text, bytes) else text.encode()
        return services.import_targets(actor=actor or self.karim, data=data)

    def errors(self, text):
        with self.assertRaises(services.ImportFailed) as caught:
            self.load(text)
        self.assertFalse(Target.objects.exists())
        self.assertFalse(AuditLog.objects.filter(action='target.created').exists())
        return caught.exception.errors

    def test_import(self):
        text = '\ufeffAddress,Reason,include_subdomains,max_requests_per_second\r\n'
        text += '10.0.0.0/24,"Office, first floor",,\r\n\r\nexample.com,Website,Yes,20\r\n'
        self.assertEqual(len(self.load(text)), 2)
        target = Target.objects.get(value='example.com')
        self.assertEqual((target.include_subdomains, target.max_requests_per_second), (True, 20))
        self.assertEqual(set(Target.objects.values_list('approval_status', flat=True)), {'pending'})

    def test_every_wrong_line_is_reported_and_nothing_is_saved(self):
        lines = [
            'address,reason,include_subdomains,max_requests_per_second',
            '10.0.0.1,Good,,',
            '10.0.0.1,Twice,,',
            '10.0.0.0/8,Large,,',
            '10.0.0.2,,,',
            ',No address,,',
            'example.com,x,maybe,',
            'example.com,x,,fast',
            'example.com,x,,900',
            '10.0.0.3,x,yes,',
            'example.com,x',
            'example.com,x,,,,',
        ]
        errors = self.errors('\n'.join(lines))
        self.assertEqual([error.split(':')[0] for error in errors], [f'Line {n}' for n in range(3, 13)])
        self.assertIn('already in the list', errors[0])

    def test_files_that_cannot_be_read(self):
        for data in [
            '',
            'address,reason\n',
            'address\n10.0.0.1',
            'address,reason,colour\n10.0.0.1,x,red',
            'address,reason,reason\n10.0.0.1,x,y',
            'address,reason\n10.0.0.1,"x',
            'address,reason\n10.0.0.1,\0',
            b'\xff\xfe\x00',
            b'a' * (MAX_BYTES + 1),
            'address,reason\n' + '10.0.0.1,x\n' * (MAX_ROWS + 1),
        ]:
            with self.subTest(data=data[:40]):
                self.assertTrue(self.errors(data))

    def test_who_may_import(self):
        with self.assertRaises(PermissionDenied):
            self.load('address,reason\n10.0.0.1,x', self.rina)
