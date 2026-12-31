from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.settings.services import save_settings
from apps.vulnerabilities.forms import VulnerabilityForm
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services.records import save_vulnerability
from apps.vulnerabilities.services.workflow import transition

from .test_transitions import fixture


class DeadlineTests(TestCase):
    def setUp(self):
        self.actor, self.item = fixture()

    def create(self, severity):
        return Vulnerability.objects.create(
            created_at=timezone.now(), asset=self.item.asset, title='test', severity=severity, bug_type='xss'
        )

    def test_defaults(self):
        for severity, days in [('critical', 2), ('high', 7), ('medium', 15), ('low', 30), ('informational', None)]:
            with self.subTest(severity=severity):
                item = self.create(severity)
                self.assertEqual(item.due_date, item.created_at + timedelta(days=days) if days else None)

    def test_custom_days_and_dst(self):
        save_settings(
            self.actor,
            time_zone='America/New_York',
            sla_critical_days=1,
            sla_high_days=3,
            sla_medium_days=8,
            sla_low_days=9,
        )
        with patch('django.utils.timezone.now', return_value=datetime(2026, 3, 7, 17, tzinfo=UTC)):
            for severity, days in [('critical', 1), ('high', 3), ('medium', 8), ('low', 9)]:
                item = self.create(severity)
                self.assertEqual(item.due_date, item.created_at + timedelta(days=days, hours=-1))
        self.item.refresh_from_db()
        self.assertEqual(self.item.due_date, self.item.created_at + timedelta(days=7))

    def edit(self, item, severity):
        form = VulnerabilityForm(
            {
                'asset': item.asset_id,
                'title': 'test',
                'description': 'test',
                'severity': severity,
                'priority': 'high',
                'bug_type': 'xss',
                'due_date': '2099-01-01',
            },
            instance=item,
            actor=self.actor,
        )
        self.assertTrue(form.is_valid(), form.errors)
        return save_vulnerability(self.actor, form)

    def test_raise_shortens_and_lower_never_extends(self):
        item = self.edit(self.item, 'critical')
        self.assertEqual(item.due_date, item.created_at + timedelta(days=2))
        before = item.due_date
        self.assertEqual(self.edit(item, 'low').due_date, before)

    def test_reopening_keeps_deadline_and_resets_start(self):
        item = self.item
        Vulnerability.objects.update(status='closed')
        now = timezone.now() + timedelta(days=20)
        with patch('django.utils.timezone.now', return_value=now):
            reopened = transition(item.pk, 'reopened', self.actor, reason='again')
        self.assertEqual(reopened.due_date, now + timedelta(days=7))
        self.assertEqual(reopened.status_history.get().previous_due_date, item.due_date)
        self.assertEqual(self.edit(reopened, 'critical').due_date, now + timedelta(days=2))
