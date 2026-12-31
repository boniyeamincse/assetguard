from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.assets.models import Asset
from apps.teams.models import Membership, Team
from apps.vulnerabilities.models import Vulnerability, VulnerabilityEvidence

User = get_user_model()


class VulnerabilityAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name, role in (
            ('admin', 'super_admin'),
            ('security', 'security_team'),
            ('management', 'management_viewer'),
            ('lead', 'software_team'),
            ('rina', 'software_team'),
            ('outsider', 'software_team'),
        ):
            person = User.objects.create_user(name, f'{name}@example.com', 'x', first_name=name, role_id=role)
            setattr(cls, name, person)
        cls.team = Team.objects.create(team_name='Payments', team_type='software')
        cls.other_team = Team.objects.create(team_name='Portal', team_type='software')
        Membership.objects.create(team=cls.team, user=cls.lead, role_id=Role.TEAM_LEADER)
        Membership.objects.create(team=cls.team, user=cls.rina)
        cls.asset = Asset.objects.create(asset_name='asset', asset_type='api', software_team=cls.team)
        cls.vulnerability = Vulnerability.objects.create(
            asset=cls.asset, title='title', description='d', bug_type='xss', severity='high', reported_by=cls.security
        )

    def url(self, name):
        return reverse(f'vulnerabilities:{name}', args=[self.vulnerability.pk])

    def post(self, person, name, **data):
        self.client.force_login(person)
        response = self.client.post(self.url(name), data)
        self.vulnerability.refresh_from_db()
        return response.status_code

    def test_a_leader_assigns_only_to_their_team(self):
        for data in ({'assigned_to': self.outsider.pk}, {'assigned_team': self.other_team.pk}):
            self.post(self.lead, 'vulnerability_assign', **data)
            self.assertEqual(self.vulnerability.status, 'new')
        self.post(self.lead, 'vulnerability_assign', assigned_to=self.rina.pk, assigned_team=self.team.pk)
        self.assertEqual((self.vulnerability.assigned_to, self.vulnerability.status), (self.rina, 'assigned'))

    def test_work_is_for_the_assigned_person(self):
        Vulnerability.objects.update(status='assigned', assigned_to=self.rina)
        for person, status in ((self.outsider, 404), (self.lead, 403), (self.management, 403)):
            with self.subTest(person=person.username):
                self.assertEqual(self.post(person, 'mark_in_progress'), status)
                self.assertEqual(self.post(person, 'resolve_bug'), status)
        self.post(self.rina, 'mark_in_progress')
        self.assertEqual(self.vulnerability.status, 'in_progress')

    def test_only_super_admins_accept_a_risk(self):
        self.assertEqual(self.post(self.security, 'vulnerability_update_status', status='risk_accepted'), 403)
        self.assertEqual(self.vulnerability.status, 'new')
        self.post(self.security, 'vulnerability_update_status', status='triaged')
        self.assertEqual(self.vulnerability.status, 'triaged')
        self.post(
            self.admin,
            'vulnerability_update_status',
            status='risk_accepted',
            reason='temporary exception',
            risk_accepted_until=timezone.localdate() + timedelta(days=30),
        )
        self.assertEqual(self.vulnerability.status, 'risk_accepted')

    def test_get_changes_nothing(self):
        self.client.force_login(self.admin)
        for name in (
            'vulnerability_assign',
            'vulnerability_update_status',
            'vulnerability_retest',
            'comment_add',
            'evidence_upload',
            'evidence_delete',
            'vulnerability_close',
            'vulnerability_reopen',
            'reopen_bug',
            'mark_in_progress',
            'resolve_bug',
        ):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(self.url(name)).status_code, 405)

    def test_evidence_is_hidden_from_management_and_deleted_by_its_uploader(self):
        Vulnerability.objects.update(assigned_to=self.rina)
        details = {'file': 'x.png', 'file_type': 'image/png', 'file_size': 1, 'vulnerability': self.vulnerability}
        own = VulnerabilityEvidence.objects.create(file_name='own.png', uploaded_by=self.rina, **details)
        others = VulnerabilityEvidence.objects.create(file_name='others.png', uploaded_by=self.security, **details)
        self.client.force_login(self.management)
        self.assertNotContains(self.client.get(self.url('vulnerability_detail')), 'own.png')
        self.client.force_login(self.rina)
        self.assertContains(self.client.get(self.url('vulnerability_detail')), 'others.png')
        for evidence, status in ((others, 403), (own, 302)):
            address = reverse('vulnerabilities:evidence_delete', args=[evidence.pk])
            self.assertEqual(self.client.post(address).status_code, status)
        self.assertEqual(list(VulnerabilityEvidence.objects.all()), [others])

    def test_buttons_match_permissions(self):
        Vulnerability.objects.update(status='assigned', assigned_to=self.rina)
        expected = {
            self.management: [],
            self.rina: ['comment_add', 'mark_in_progress', 'evidence_upload'],
            self.lead: ['comment_add', 'vulnerability_assign', 'evidence_upload'],
            self.security: [
                'comment_add',
                'vulnerability_assign',
                'mark_in_progress',
                'evidence_upload',
                'vulnerability_edit',
            ],
        }
        for person, shown in expected.items():
            self.client.force_login(person)
            page = self.client.get(self.url('vulnerability_detail')).content.decode()
            for name in expected[self.security]:
                with self.subTest(person=person.username, name=name):
                    self.assertEqual(self.url(name) in page, name in shown)

    def test_edit_leaves_out_what_the_role_does_not_allow(self):
        role = Role.objects.create(
            code='editor',
            name='Editor',
            scope='all',
            permissions=['assets.view', 'vulnerabilities.view', 'vulnerabilities.triage'],
        )
        editor = User.objects.create_user('editor', 'editor@example.com', 'x', role=role)
        data = {'asset': self.asset.pk, 'title': 'new', 'description': 'd', 'bug_type': 'xss', 'priority': 'low'}
        self.post(editor, 'vulnerability_edit', **data, severity='low', assigned_to=self.outsider.pk)
        self.assertEqual(self.vulnerability.title, 'new')
        self.assertEqual((self.vulnerability.severity, self.vulnerability.assigned_to), ('high', None))
