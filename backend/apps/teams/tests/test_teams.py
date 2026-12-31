from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.teams import services
from apps.teams.models import Membership, Team
from core.permissions import can

User = get_user_model()


class TeamTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        names = {
            'admin': 'super_admin',
            'security': 'security_team',
            'lead': 'software_team',
            'rina': 'software_team',
            'karim': 'software_team',
        }
        for name, role in names.items():
            person = User.objects.create_user(name, f'{name}@example.com', 'x', first_name=name, role_id=role)
            setattr(cls, name, person)
        cls.payments = Team.objects.create(team_name='Payments', team_type='software')
        cls.portal = Team.objects.create(team_name='Portal', team_type='software')
        cls.leader, cls.member = Role.objects.get(pk='team_leader'), Role.objects.get(pk='team_member')
        Membership.objects.create(team=cls.payments, user=cls.lead, role=cls.leader)
        Membership.objects.create(team=cls.payments, user=cls.rina)
        Membership.objects.create(team=cls.portal, user=cls.lead)

    def setUp(self):  # access is read once for each user object
        self.lead = User.objects.get(pk=self.lead.pk)
        self.rina = User.objects.get(pk=self.rina.pk)

    def team_roles(self, team):
        return dict(team.memberships.values_list('user__username', 'role_id'))


class TeamAccessTests(TeamTestCase):
    def test_a_leader_leads_only_their_team(self):
        self.assertTrue(can(self.lead, 'teams.manage', self.payments))
        self.assertFalse(can(self.lead, 'teams.manage', self.portal))
        self.assertFalse(can(self.rina, 'teams.manage', self.payments))

    def test_people_see_only_their_teams(self):
        for person, names in ((self.lead, ['Payments', 'Portal']), (self.rina, ['Payments']), (self.karim, [])):
            with self.subTest(person=person.username):
                teams = Team.objects.allowed(person, 'teams.view').values_list('team_name', flat=True)
                self.assertCountEqual(teams, names)
        self.assertEqual(Team.objects.allowed(self.security, 'teams.view').count(), 2)

    def test_an_inactive_team_gives_no_access(self):
        self.payments.status = 'inactive'
        self.payments.save()
        self.assertFalse(can(self.lead, 'teams.manage', self.payments))


class TeamServiceTests(TeamTestCase):
    def test_whoever_creates_a_team_leads_it(self):
        team = services.create_team(actor=self.karim, team_name='New', team_type='software', members=[self.rina])
        self.assertEqual(self.team_roles(team), {'karim': 'team_leader', 'rina': 'team_member'})
        team = services.create_team(actor=self.admin, team_name='Other', team_type='software', members=[self.rina])
        self.assertEqual(self.team_roles(team), {'rina': 'team_member'})

    def test_adding_keeps_the_role_of_present_members(self):
        added = services.add_members(
            actor=self.lead, team_id=self.payments.pk, users=[self.karim, self.lead], role=self.member
        )
        self.assertEqual(added, [self.karim])
        expected = {'lead': 'team_leader', 'rina': 'team_member', 'karim': 'team_member'}
        self.assertEqual(self.team_roles(self.payments), expected)

    def test_a_team_may_have_several_leaders(self):
        change = {'actor': self.lead, 'team_id': self.payments.pk, 'user_id': self.rina.pk}
        services.change_member_role(**change, role=self.leader)
        self.assertEqual(self.team_roles(self.payments), {'lead': 'team_leader', 'rina': 'team_leader'})

    def test_a_leader_cannot_give_or_touch_a_stronger_team_role(self):
        strong = Role.objects.create(code='strong', name='Strong', kind='team', permissions=['vulnerabilities.triage'])
        target = {'actor': self.lead, 'team_id': self.payments.pk, 'user_id': self.rina.pk}
        with self.assertRaises(PermissionDenied):
            services.change_member_role(**target, role=strong)
        Membership.objects.filter(user=self.rina).update(role=strong)
        for action in (
            lambda: services.change_member_role(**target, role=self.member),
            lambda: services.remove_member(**target),
        ):
            with self.assertRaises(PermissionDenied):
                action()

    def test_members_and_other_teams_leaders_change_nothing(self):
        for actor, team in ((self.rina, self.payments), (self.lead, self.portal), (self.security, self.payments)):
            with self.subTest(actor=actor.username), self.assertRaises(PermissionDenied):
                services.add_members(actor=actor, team_id=team.pk, users=[self.karim], role=self.member)

    def test_refuses_account_roles_and_inactive_people(self):
        add = {'actor': self.admin, 'team_id': self.portal.pk, 'users': [self.karim]}
        with self.assertRaises(ValidationError):
            services.add_members(**add, role=self.admin.role)
        self.karim.is_active = False
        with self.assertRaises(ValidationError):
            services.add_members(**add, role=self.member)

    def test_a_leader_cannot_switch_the_team_off_or_delete_it(self):
        with self.assertRaises(PermissionDenied):
            services.update_team(actor=self.lead, team_id=self.payments.pk, changes={'status': 'inactive'})
        with self.assertRaises(PermissionDenied):
            services.delete_team(actor=self.lead, team_id=self.payments.pk)
        services.update_team(actor=self.lead, team_id=self.payments.pk, changes={'description': 'Cards'})


class TeamPageTests(TeamTestCase):
    def url(self, name, *args):
        return reverse(f'teams:{name}', args=[self.payments.pk, *args])

    def test_leader_manages_members_on_the_page(self):
        self.client.force_login(self.lead)
        page = self.client.get(self.url('team_detail'))
        self.assertContains(page, 'Add Member')
        self.client.post(self.url('add_members'), {'users': [self.karim.pk], 'role': 'team_member'})
        self.client.post(self.url('change_member_role', self.karim.pk), {'role': 'team_leader'})
        self.assertEqual(self.team_roles(self.payments)['karim'], 'team_leader')
        self.client.post(self.url('remove_member', self.karim.pk))
        self.assertNotIn('karim', self.team_roles(self.payments))
        self.assertEqual(self.client.post(self.url('remove_member', self.karim.pk)).status_code, 404)

    def test_member_sees_the_team_without_actions(self):
        self.client.force_login(self.rina)
        page = self.client.get(self.url('team_detail'))
        self.assertContains(page, 'Payments')
        self.assertNotContains(page, 'Add Member')
        self.assertEqual(self.client.get(self.url('team_edit')).status_code, 403)
        self.assertEqual(self.client.post(self.url('remove_member', self.lead.pk)).status_code, 403)

    def test_hidden_team_looks_like_a_missing_one(self):
        self.client.force_login(self.karim)
        self.assertEqual(self.client.get(self.url('team_detail')).status_code, 404)

    def test_member_actions_need_post_and_sign_in(self):
        remove = self.url('remove_member', self.rina.pk)
        self.assertIn('login', self.client.post(remove).url)
        self.client.force_login(self.lead)
        self.assertEqual(self.client.get(remove).status_code, 405)
        self.assertIn('rina', self.team_roles(self.payments))

    def test_anyone_with_the_permission_creates_a_team_from_several_people(self):
        self.client.force_login(self.karim)
        data = {'team_name': 'New', 'team_type': 'software', 'status': 'active', 'members': [self.rina.pk]}
        response = self.client.post(reverse('teams:team_create'), data, follow=True)
        self.assertContains(response, 'Team New saved.')
        self.assertContains(response, 'Add Member')

    def test_leader_edits_without_the_status(self):
        self.client.force_login(self.lead)
        data = {'team_name': 'Payments', 'team_type': 'software', 'description': 'Cards', 'status': 'inactive'}
        self.client.post(self.url('team_edit'), data)
        self.payments.refresh_from_db()
        self.assertEqual((self.payments.description, self.payments.status), ('Cards', 'active'))

    def test_deletion_is_confirmed(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.post(self.url('team_delete'), follow=True), 'deleted successfully')
