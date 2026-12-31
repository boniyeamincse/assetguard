"""Every permission with every built-in role, and every URL with every built-in role."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import URLResolver, get_resolver, reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.assets.models import Asset
from apps.assets.selectors.assets import visible_assets
from apps.notifications.models import Notification
from apps.targets.models import Exclusion, Target
from apps.teams.models import Membership, Team
from apps.vulnerabilities.models import Vulnerability, VulnerabilityEvidence
from core.permissions import can
from core.permissions.catalog import PERMISSIONS

User = get_user_model()

# Pages that every signed-in user has, about themselves or already limited to what they may see.
PERSONAL = {
    'accounts:profile',
    'accounts:change_password',
    'dashboard:dashboard',
    'notifications:notification_list',
    'notifications:mark_read',
    'notifications:mark_all_read',
    'notifications:delete',
}
PUBLIC = {
    'home',
    'accounts:login',
    'accounts:logout',
    'accounts:forgot_password',
    'accounts:forgot_password_sent',
    'accounts:choose_password',
}

ALL = {'owned', 'team', 'other', 'task'}
READ = 'assets.view vulnerabilities.view teams.view'
SECURITY = 'assets.edit ' + ' '.join(
    f'vulnerabilities.{name}'
    for name in [
        'view_evidence',
        'manage_evidence',
        'report',
        'triage',
        'change_severity',
        'assign',
        'work',
        'retest',
        'reopen',
        'comment',
    ]
)
V = 'vulnerabilities.'

# For each person: which records each permission reaches. Anything not named here must reach nothing.
# Each record stands for an asset and the vulnerability on it: "owned" belongs to the owner, "team" to the Payments
# team, "task" is assigned to Rina, "other" to nobody. Teams are "Payments" and "Portal".
REACH = {
    'admin': dict.fromkeys(
        [code for code, permission in PERMISSIONS.items() if permission.area in ('assets', 'vulnerabilities')], ALL
    ),
    'security': dict.fromkeys(f'{READ} {SECURITY}'.split(), ALL),
    'management': dict.fromkeys(READ.split(), ALL),
    'owner': dict.fromkeys(f'assets.view {V}view {V}view_evidence {V}reopen {V}comment'.split(), {'owned'}),
    'lead': dict.fromkeys(
        f'assets.view {V}view {V}view_evidence {V}manage_evidence {V}assign {V}comment'.split(), {'team'}
    ),
    'rina': {
        'assets.view': {'team', 'task'},
        **dict.fromkeys(f'{V}view {V}view_evidence {V}manage_evidence {V}work {V}comment'.split(), {'task'}),
    },
}
TEAMS = {
    'admin': {'teams.view': 2, 'teams.manage': 2, 'teams.delete': 2},
    'security': {'teams.view': 2},
    'management': {'teams.view': 2},
    'owner': {},
    'lead': {'teams.view': 1, 'teams.manage': 1},
    'rina': {'teams.view': 1},
}
INSTALLATION = {
    'admin': {code for code, permission in PERMISSIONS.items() if not permission.scoped},
    'security': {'assets.add', 'targets.view', 'targets.add', 'scans.view', 'scans.run', 'teams.create'},
    'management': set(),
    'owner': {'teams.create'},
    'lead': {'teams.create'},
    'rina': {'teams.create'},
}


def urls(resolver=None, prefix=''):
    """Walk all application routes, including routes outside a namespace."""
    for pattern in (resolver or get_resolver()).url_patterns:
        if isinstance(pattern, URLResolver):
            if pattern.namespace != 'admin':
                namespace = f'{pattern.namespace}:' if pattern.namespace else ''
                yield from urls(pattern, prefix + namespace)
        else:
            yield f'{prefix}{pattern.name}', pattern


def permission_of(pattern):
    view = getattr(pattern.callback, 'view_class', pattern.callback)
    return getattr(view, 'permission', None)


class PermissionTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        roles = {
            'admin': 'super_admin',
            'security': 'security_team',
            'management': 'management_viewer',
            'owner': 'project_owner',
            'lead': 'software_team',
            'rina': 'software_team',
        }
        cls.people = {
            name: User.objects.create_user(name, f'{name}@example.com', 'x', first_name=name, role_id=role)
            for name, role in roles.items()
        }
        payments = Team.objects.create(team_name='Payments', team_type='software')
        cls.portal = Team.objects.create(team_name='Portal', team_type='software')
        Membership.objects.create(team=payments, user=cls.people['lead'], role_id=Role.TEAM_LEADER)
        Membership.objects.create(team=payments, user=cls.people['rina'])
        owners = {'owned': {'project_owner': cls.people['owner']}, 'team': {'software_team': payments}}
        tasks = {'task': {'assigned_to': cls.people['rina']}}
        for name in ('owned', 'team', 'other', 'task'):
            asset = Asset.objects.create(asset_name=name, asset_type='api', **owners.get(name, {}))
            Vulnerability.objects.create(
                asset=asset, title=name, description='d', bug_type='xss', severity='critical', **tasks.get(name, {})
            )

    def setUp(self):  # access is read once for each user object
        self.people = {name: User.objects.get(pk=person.pk) for name, person in self.people.items()}


class PolicyTests(PermissionTestCase):
    def test_every_role_reaches_exactly_the_expected_records(self):
        for name, person in self.people.items():
            for code, permission in PERMISSIONS.items():
                if permission.area not in ('assets', 'vulnerabilities') or not permission.scoped:
                    continue
                model, field = (Asset, 'asset_name') if permission.area == 'assets' else (Vulnerability, 'title')
                with self.subTest(person=name, code=code):
                    records = model.objects.allowed(person, code)
                    self.assertCountEqual(records.values_list(field, flat=True), REACH[name].get(code, set()))
                    for record in model.objects.all():
                        self.assertEqual(can(person, code, record), record in records)

    def test_teams_and_installation_permissions(self):
        for name, person in self.people.items():
            for code, permission in PERMISSIONS.items():
                with self.subTest(person=name, code=code):
                    if permission.area == 'teams' and permission.scoped:
                        self.assertEqual(Team.objects.allowed(person, code).count(), TEAMS[name].get(code, 0))
                    elif not permission.scoped:
                        self.assertEqual(can(person, code), code in INSTALLATION[name])

    def test_inactive_and_signed_out_people_may_do_nothing(self):
        self.people['admin'].is_active = False
        for person in (AnonymousUser(), self.people['admin']):
            self.assertFalse(any(can(person, code) for code in PERMISSIONS))

    def test_a_misspelled_code_is_an_error(self):
        with self.assertRaises(KeyError):
            can(self.people['admin'], 'assets.veiw')

    def test_built_in_roles_use_known_permissions(self):
        for role in Role.objects.all():
            self.assertLessEqual(set(role.permissions), PERMISSIONS.keys())


class UrlTests(PermissionTestCase):
    @override_settings(EMAIL_ENABLED=True)
    def test_public_and_personal_pages(self):
        self.assertLessEqual(PUBLIC | PERSONAL, {name for name, _ in urls()})
        for person in [None, *self.people.values()]:
            self.client.logout()
            if person:
                self.client.force_login(person)
            for name in sorted(PUBLIC | PERSONAL):
                with self.subTest(url=name, user=person):
                    args = ['MQ', 'invalid'] if name == 'accounts:choose_password' else []
                    if name in {'notifications:mark_read', 'notifications:delete'}:
                        recipient = self.people['owner'] if person != self.people['owner'] else self.people['rina']
                        notice = Notification.objects.create(recipient=recipient, notification_type='system_alert')
                        args = [notice.pk]
                    address = reverse(name, args=args)
                    action = name in {'notifications:mark_read', 'notifications:delete', 'notifications:mark_all_read'}
                    response = self.client.post(address) if action else self.client.get(address)
                    if name in PERSONAL and not person:
                        self.assertIn('login', response.url)
                    elif action and args:
                        self.assertEqual(response.status_code, 404)
                        notice.refresh_from_db()
                        self.assertFalse(notice.is_read or notice.is_deleted)
                    elif name == 'accounts:logout':
                        self.assertEqual(response.status_code, 405)
                    elif action or name == 'home' or (person and name == 'accounts:login'):
                        self.assertEqual(response.status_code, 302)
                    else:
                        self.assertEqual(response.status_code, 200)

    def test_every_url_has_a_permission_entry(self):
        for name, pattern in urls():
            with self.subTest(url=name):
                if name in PERSONAL | PUBLIC:
                    self.assertIsNone(permission_of(pattern))
                else:
                    self.assertIn(permission_of(pattern), PERMISSIONS)

    def address(self, name, pattern, record):
        """The URL for the record that nobody is responsible for."""
        ids = {
            'accounts': self.people['management'].pk,
            'teams': self.portal.pk,
            'assets': record.asset_id,
            'vulnerabilities': record.pk,
            'targets': self.exclusion.target_id,
        }
        values = {
            'pk': ids.get(name.split(':')[0]),
            'asset_id': record.asset_id,
            'exclusion_id': self.exclusion.pk,
            'user_id': self.people['rina'].pk,
            'kind': 'account',
        }
        if ':role_' in name:
            values['pk'] = 'project_owner'
        if name in {'vulnerabilities:evidence_delete', 'vulnerabilities:evidence_download'}:
            values['pk'] = self.evidence.pk
        return reverse(name, kwargs={key: values[key] for key in pattern.pattern.converters})

    def test_every_url_with_every_role(self):
        other = Vulnerability.objects.get(title='other')
        self.evidence = VulnerabilityEvidence.objects.create(
            vulnerability=other, file=SimpleUploadedFile('test.txt', b'test'), file_name='x', file_type='x', file_size=1
        )
        target = Target.objects.create(kind='cidr', value='192.0.2.0/24', permission_note='Test network')
        self.exclusion = Exclusion.objects.create(target=target, kind='ip', value='192.0.2.9', reason='Printer')
        for name, pattern in urls():
            if name in PERSONAL | PUBLIC:
                continue
            address, code = self.address(name, pattern, other), permission_of(pattern)
            self.client.logout()
            for method in (self.client.get, self.client.post):
                self.assertIn('login', method(address).url)
            for person in self.people.values():
                self.client.force_login(person)
                with self.subTest(url=name, person=person.username):
                    status = self.client.get(address).status_code
                    if not can(person, code):
                        self.assertIn(status, (403, 404))
                        self.assertIn(self.client.post(address).status_code, (403, 404))
                    elif person.username in ('owner', 'lead', 'rina') and pattern.pattern.converters:
                        # Hidden record. An address for only GET or only POST gives 405 for the other.
                        statuses = {status, self.client.post(address).status_code}
                        self.assertIn(404, statuses)
                        self.assertLessEqual(statuses, {404, 405})
                    else:
                        self.assertIn(status, (200, 302, 405))


class VisibleCountTests(PermissionTestCase):
    """ACC-4: numbers and downloads never include hidden records."""

    def get(self, person, name, *args, **query):
        self.client.force_login(self.people[person])
        return self.client.get(reverse(name, args=args), query)

    def test_dashboard(self):
        for person, assets, vulnerabilities in (('admin', 4, 4), ('owner', 1, 1), ('lead', 1, 1), ('rina', 2, 1)):
            with self.subTest(person=person):
                context = self.get(person, 'dashboard:dashboard').context
                self.assertEqual((context['total_assets'], context['total_vulnerabilities']), (assets, vulnerabilities))
                self.assertEqual(context['critical_open'], vulnerabilities)
                self.assertEqual(len(context['recent_vulnerabilities']), vulnerabilities)

    def test_asset_counts_leave_out_hidden_vulnerabilities(self):
        counts = {asset.asset_name: asset.get_vulnerability_count() for asset in visible_assets(self.people['rina'])}
        self.assertEqual(counts, {'team': 0, 'task': 1})
        page = self.get('rina', 'assets:asset_detail', Asset.objects.get(asset_name='team').pk)
        self.assertContains(page, 'No vulnerabilities for this asset')
        note = 'Numbers include only vulnerabilities you have access to.'
        for person, shown in (('rina', True), ('security', False)):
            page = self.get(person, 'assets:asset_list').content.decode()
            self.assertEqual(note in page, shown)

    def test_reports_and_downloads(self):
        Vulnerability.objects.update(due_date=timezone.now() - timedelta(days=1))
        for name, key in (
            ('asset_report', 'assets'),
            ('vulnerability_report', 'vulnerabilities'),
            ('overdue_report', 'vulnerabilities'),
        ):
            with self.subTest(name=name):
                self.assertEqual(len(self.get('owner', f'reports:{name}').context[key]), 1)
        self.assertEqual(len(self.get('rina', 'reports:team_report').context['teams']), 1)
        rows = self.get('owner', 'reports:export_csv').content.decode().splitlines()
        self.assertEqual(len(rows), 2)
        self.assertIn('owned', rows[1])

    def test_pdf_of_a_hidden_asset_is_not_found(self):
        hidden, owned = (Asset.objects.get(asset_name=name).pk for name in ('other', 'owned'))
        self.assertEqual(self.get('owner', 'reports:export_asset_pdf', asset_id=hidden).status_code, 404)
        self.assertEqual(self.get('owner', 'reports:export_asset_pdf', asset_id='x').status_code, 404)
        self.assertEqual(self.get('owner', 'reports:export_asset_pdf', asset_id=owned).status_code, 200)

    def test_menus_show_only_what_works(self):
        page = self.get('owner', 'dashboard:dashboard')
        self.assertContains(page, reverse('assets:asset_list'))
        for name in ('assets:asset_create', 'accounts:user_list', 'settings:general_settings', 'audit:audit_logs'):
            self.assertNotContains(page, reverse(name))


class CriticalNotificationTests(PermissionTestCase):
    def test_reporting_from_the_asset_page_notifies_those_who_see_everything(self):
        self.client.force_login(self.people['security'])
        asset = Asset.objects.get(asset_name='other')
        data = {'asset': asset.pk, 'title': 't', 'description': 'd', 'bug_type': 'xss'}
        data |= {'severity': 'critical', 'priority': 'high'}
        response = self.client.post(reverse('assets:asset_bug_create', args=[asset.pk]), data)
        self.assertRedirects(response, reverse('assets:asset_detail', args=[asset.pk]))
        recipients = Notification.objects.values_list('recipient__username', flat=True)
        self.assertCountEqual(recipients, ['admin', 'management'])
