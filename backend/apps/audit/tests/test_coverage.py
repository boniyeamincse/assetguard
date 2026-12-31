from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.accounts.services.roles import create_role
from apps.assets.models import Asset
from apps.audit.models import AuditLog
from apps.audit.services import record
from apps.settings.models import SystemSetting
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services.workflow import transition

SECRET = 'private-content-42'


class AuditCoverageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.actor = get_user_model().objects.create_user('root', 'root@example.com', role_id='super_admin')
        cls.asset = Asset.objects.create(asset_type='api', asset_name='demo')
        cls.item = Vulnerability.objects.create(asset=cls.asset, title='sample', severity='low', bug_type='xss')

    def setUp(self):
        self.client.force_login(self.actor)

    def entry(self, action):
        return AuditLog.objects.get(action=action)

    def test_custom_role_cannot_read_log_even_with_legacy_grant(self):
        role = Role.objects.create(code='legacy', name='Legacy', permissions=['audit.view'])
        user = get_user_model().objects.create_user('old', 'old@example.com', role=role)
        self.client.force_login(user)
        url = reverse('audit:audit_logs')
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertNotContains(self.client.get(reverse('dashboard:dashboard')), url)
        with self.assertRaises(ValidationError):
            create_role(actor=self.actor, kind='account', name='New', permissions=['audit.view'])
        self.client.force_login(self.actor)
        self.assertNotContains(self.client.get(reverse('accounts:role_create', args=['account'])), 'value="audit.view"')

    def test_address_needs_both_proxy_settings(self):
        req = RequestFactory().get('/', REMOTE_ADDR='192.0.2.1', HTTP_X_FORWARDED_FOR='192.0.2.2, 192.0.2.3')
        for proto, forward in [(False, False), (False, True), (True, False), (True, True)]:
            with self.settings(USE_X_FORWARDED_PROTO=proto, USE_X_FORWARDED_FOR=forward):
                entry = record(self.actor, 'user.signed_in', request=req)
                self.assertEqual(entry.ip_address, '192.0.2.3' if proto and forward else '192.0.2.1')

    def test_secret_keys_never_reach_storage(self):
        record(
            self.actor,
            'user.updated',
            new={
                'phone': '12',
                'password': SECRET,
                'api_token': SECRET,
                'cookies': SECRET,
                'file': SECRET,
                'evidence': SECRET,
            },
        )
        self.assertEqual(self.entry('user.updated').new_value, {'phone': '12'})

    def test_status_and_assignment_roll_back_with_history(self):
        with self.assertRaises(RuntimeError), transaction.atomic():
            transition(self.item.pk, 'assigned', self.actor, user=self.actor)
            self.assertEqual(self.entry('vulnerability.status_changed').old_value['status'], 'new')
            self.assertEqual(self.entry('vulnerability.assigned').new_value['assigned_to_id'], self.actor.pk)
            raise RuntimeError
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'new')
        self.assertFalse(self.item.status_history.exists())
        self.assertFalse(AuditLog.objects.filter(action__startswith='vulnerability.').exists())

    def test_asset_changes_and_label_survive_deletion(self):
        data = {
            'asset_name': 'example',
            'asset_type': 'api',
            'criticality': 'low',
            'status': 'active',
            'description': SECRET,
        }
        self.client.post(reverse('assets:asset_create'), data)
        item = Asset.objects.get(asset_name='example')
        self.assertEqual(self.entry('asset.created').record_id, str(item.pk))
        url = reverse('assets:asset_edit', args=[item.pk])
        self.client.post(url, {**data, 'criticality': 'high'})
        self.assertEqual(self.entry('asset.updated').old_value, {'criticality': 'low'})
        self.client.post(reverse('assets:asset_delete', args=[item.pk]))
        self.assertIn(item.asset_code, self.entry('asset.deleted').record_label)
        self.assertNotIn(SECRET, str(list(AuditLog.objects.values())))

    def test_edit_severity_and_record_filters(self):
        data = {
            'title': 'sample',
            'asset': self.asset.pk,
            'description': SECRET,
            'bug_type': 'xss',
            'severity': 'high',
            'priority': 'high',
        }
        self.client.post(reverse('vulnerabilities:vulnerability_edit', args=[self.item.pk]), data)
        changed = self.entry('vulnerability.severity_changed')
        self.assertEqual((changed.old_value, changed.new_value), ({'severity': 'low'}, {'severity': 'high'}))
        filters = {'user': 'root', 'record': self.item.vulnerability_code, 'action': changed.action}
        for changes, expected in [({}, [changed]), ({'user': 'other'}, []), ({'record': 'other'}, [])]:
            page = self.client.get(reverse('audit:audit_logs'), {**filters, **changes})
            self.assertEqual(list(page.context['logs']), expected)
        self.assertNotIn(SECRET, str(list(AuditLog.objects.values())))

    def test_settings_log_only_actual_changes(self):
        url = reverse('settings:general_settings')
        for name in ('A', 'A', 'B'):
            self.client.post(url, {'app_name': name, 'password': SECRET})
        changes = AuditLog.objects.filter(action='setting.updated', record_label='app_name')
        self.assertEqual(changes.count(), 2)
        self.assertEqual(changes.first().old_value, {'value': 'A'})
        self.assertNotIn(SECRET, str(list(AuditLog.objects.values())))

    def test_retention_obeys_configured_age(self):
        SystemSetting.objects.create(key='audit_retention_days', value='500', setting_type='integer')
        for days in (20, 400, 600):
            with patch('django.utils.timezone.now', return_value=timezone.now() - timedelta(days=days)):
                record(self.actor, 'user.updated', label=str(days))
        with self.assertRaises(IntegrityError), transaction.atomic():
            AuditLog.objects.filter(record_label='600').delete()
        call_command('prune_audit')
        self.assertCountEqual(
            AuditLog.objects.filter(action='user.updated').values_list('record_label', flat=True), ['20', '400']
        )
        SystemSetting.objects.filter(key='audit_retention_days').update(value='1')
        call_command('prune_audit')
        self.assertTrue(AuditLog.objects.filter(record_label='20').exists())

    def test_evidence_access_and_exports(self):
        upload = SimpleUploadedFile('example.txt', SECRET.encode(), content_type='text/plain')
        self.client.post(reverse('vulnerabilities:evidence_upload', args=[self.item.pk]), {'file': upload})
        evidence = self.item.evidences.get()
        self.assertEqual(self.entry('evidence.uploaded').record_id, str(evidence.pk))
        url = reverse('vulnerabilities:evidence_download', args=[evidence.pk])
        response = self.client.get(url)
        self.assertEqual(b''.join(response.streaming_content), SECRET.encode())
        self.assertEqual(self.entry('evidence.viewed').record_id, str(evidence.pk))
        self.client.post(reverse('vulnerabilities:evidence_delete', args=[evidence.pk]))
        self.assertEqual(self.entry('evidence.deleted').record_id, str(evidence.pk))
        for name in ['export_csv', 'export_asset_pdf', 'export_vuln_pdf']:
            self.assertEqual(self.client.get(reverse('reports:' + name)).status_code, 200)
        self.assertEqual(AuditLog.objects.filter(action='report.exported').count(), 3)
        self.assertNotIn(SECRET, str(list(AuditLog.objects.values())))

    def test_failed_audit_insert_aborts_setting_change(self):
        url = reverse('settings:security_settings')
        with (
            patch('apps.audit.services.AuditLog.objects.create', side_effect=IntegrityError),
            self.assertRaises(IntegrityError),
        ):
            self.client.post(url, {'session_timeout': '1234'})
        self.assertFalse(SystemSetting.objects.exists())

    def test_retest_and_comment_text_stay_out_of_the_log(self):
        Vulnerability.objects.update(status='retesting')
        self.client.post(
            reverse('vulnerabilities:vulnerability_retest', args=[self.item.pk]), {'result': 'failed', 'note': SECRET}
        )
        self.client.post(reverse('vulnerabilities:comment_add', args=[self.item.pk]), {'comment': SECRET})
        self.assertEqual(self.entry('vulnerability.retested').new_value, {'result': 'failed'})
        self.assertEqual(self.entry('vulnerability.commented').record_label, self.item.vulnerability_code)
        self.assertEqual(self.entry('vulnerability.status_changed').new_value, {'status': 'reopened'})
        self.assertNotIn(SECRET, str(list(AuditLog.objects.values())))

    def test_missing_evidence_and_hidden_exports_are_not_recorded(self):
        evidence = self.item.evidences.create(file='missing', file_name='missing', file_size=1, file_type='text/plain')
        self.assertEqual(
            self.client.get(reverse('vulnerabilities:evidence_download', args=[evidence.pk])).status_code, 404
        )
        self.assertEqual(self.client.get(reverse('reports:export_asset_pdf'), {'asset_id': 'invalid'}).status_code, 404)
        self.assertFalse(AuditLog.objects.filter(action__in=['evidence.viewed', 'report.exported']).exists())
