from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.teams.models import Membership, Team

User = get_user_model()
CREATE = reverse('accounts:user_create')


class NewUserTeamsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin', 'admin@example.com', role_id='super_admin')
        cls.pay, cls.web = (Team.objects.create(team_name=name, team_type='software') for name in ('Pay', 'Web'))
        cls.old = Team.objects.create(team_name='Old', team_type='software', status='inactive')

    def create(self, actor, *teams, role=Role.TEAM_MEMBER, account_role='software_team', **changes):
        self.client.force_login(actor)
        data = {'username': 'karim', 'email': 'k@example.com', 'first_name': 'K', 'last_name': 'x'}
        data |= {'role': account_role, 'password1': 'Given-by-admin-1', 'password2': 'Given-by-admin-1'}
        data |= {'teams-teams': [team.pk for team in teams], 'teams-role': role}
        return self.client.post(CREATE, data | changes)

    def test_user_joins_the_chosen_teams_with_the_role(self):
        self.create(self.admin, self.pay, self.web, role=Role.TEAM_LEADER)
        roles = Membership.objects.filter(user__username='karim').values_list('team__team_name', 'role_id')
        self.assertCountEqual(roles, [('Pay', Role.TEAM_LEADER), ('Web', Role.TEAM_LEADER)])

    def test_teams_are_optional(self):
        self.create(self.admin)
        self.assertFalse(User.objects.get(username='karim').memberships.exists())

    def test_an_error_anywhere_creates_nothing(self):
        for teams, changes in (([self.old], {}), ([self.pay], {'email': 'admin@example.com'})):
            with self.subTest(changes=changes):
                self.assertEqual(self.create(self.admin, *teams, **changes).status_code, 200)
                self.assertFalse(User.objects.filter(username='karim').exists())

    def test_only_teams_and_roles_one_may_give(self):
        limited = Role.objects.create(
            code='lead_only', name='Lead only', kind='team', permissions=['teams.view', 'teams.manage']
        )
        staff = Role.objects.create(
            code='helpdesk', name='Helpdesk', kind='account', permissions=['users.manage', 'teams.view']
        )
        helper = User.objects.create_user('helper', 'h@example.com', role=staff)
        nothing = Role.objects.create(code='nothing', name='Nothing', kind='account').pk
        self.client.force_login(helper)
        self.assertNotContains(self.client.get(CREATE), 'Role in these teams')

        Membership.objects.create(team=self.pay, user=helper, role=limited)
        for team, role in ((self.web, limited.pk), (self.pay, Role.TEAM_LEADER)):
            with self.subTest(team=team, role=role):
                self.assertEqual(self.create(helper, team, role=role, account_role=nothing).status_code, 200)
                self.assertFalse(User.objects.filter(username='karim').exists())
        self.create(helper, self.pay, role=limited.pk, account_role=nothing)
        self.assertEqual(Membership.objects.get(user__username='karim').role, limited)


class TeamListPageTests(TestCase):
    def test_menu_offers_creation_only_with_the_permission(self):
        for role, shown in (('super_admin', True), ('software_team', True), ('management_viewer', False)):
            with self.subTest(role=role):
                self.client.force_login(User.objects.create_user(role, f'{role}@example.com', role_id=role))
                page = self.client.get(reverse('accounts:profile')).content.decode()
                self.assertEqual(reverse('teams:team_create') in page, shown)

    def test_page_links_keep_the_filters(self):
        self.client.force_login(User.objects.create_user('admin', role_id='super_admin'))
        Team.objects.bulk_create(Team(team_name=f't{n}', team_type='software') for n in range(21))
        page = self.client.get(reverse('teams:team_list'), {'type': 'software', 'status': 'active'})
        self.assertContains(page, '?type=software&amp;status=active&amp;page=2')
