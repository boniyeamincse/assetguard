from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import Role
from apps.assets.models import Asset
from apps.teams.models import Team
from apps.vulnerabilities.models import Vulnerability

User = get_user_model()


class AssetAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.security = User.objects.create_user('security', 'security@example.com', 'x', role_id='security_team')
        cls.asset = Asset.objects.create(asset_name='asset', asset_type='api', project_owner=cls.security)

    def edit(self, person, **changes):
        self.client.force_login(person)
        data = {'asset_name': 'new', 'asset_type': 'api', 'criticality': 'low', 'status': 'active', **changes}
        response = self.client.post(reverse('assets:asset_edit', args=[self.asset.pk]), data)
        self.asset.refresh_from_db()
        return response

    def test_security_edits_but_does_not_delete(self):
        self.edit(self.security)
        self.assertEqual(self.asset.asset_name, 'new')
        self.assertEqual(self.client.post(reverse('assets:asset_delete', args=[self.asset.pk])).status_code, 403)
        self.assertNotContains(
            self.client.get(reverse('assets:asset_list')), reverse('assets:asset_delete', args=[self.asset.pk])
        )

    def test_form_keeps_a_team_the_editor_cannot_see(self):
        role = Role.objects.create(code='x', name='x', scope='all', permissions=['assets.view', 'assets.edit'])
        editor = User.objects.create_user('editor', 'editor@example.com', 'x', role=role)
        hidden, other = (Team.objects.create(team_name=name, team_type='software') for name in ('hidden', 'other'))
        Asset.objects.update(software_team=hidden)
        self.edit(editor, software_team=hidden.pk)
        self.assertEqual((self.asset.asset_name, self.asset.software_team), ('new', hidden))
        self.assertEqual(self.edit(editor, software_team=other.pk).status_code, 200)
        self.assertEqual(self.asset.software_team, hidden)

    def test_list_runs_the_same_number_of_queries_for_more_records(self):
        self.client.force_login(self.security)
        address = reverse('assets:asset_list')
        self.client.get(address)

        def count():
            with CaptureQueriesContext(connection) as captured:
                self.client.get(address)
            return len(captured)

        before = count()
        for name in 'abcdef':
            asset = Asset.objects.create(asset_name=name, asset_type='api')
            Vulnerability.objects.create(asset=asset, title='t', description='d', bug_type='xss', severity='low')
        self.assertEqual(count(), before)
