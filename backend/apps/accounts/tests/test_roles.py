from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Role
from apps.accounts.services.roles import create_role, delete_role, update_role
from apps.accounts.services.users import create_user, delete_user, may_manage, reset_password, update_user
from apps.teams.models import Membership, Team
from core.permissions import can

User = get_user_model()


def role(code, *permissions, kind='account', scope='all'):
    return Role.objects.create(code=code, name=code, kind=kind, scope=scope, permissions=list(permissions))


def user(username, role_id):
    return User.objects.create_user(username, f'{username}@example.com', 'right-password', role_id=role_id)


class RoleTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = user('admin', 'super_admin')
        role('hr', 'users.manage', 'roles.manage', 'assets.view', 'teams.view')
        cls.hr = user('hr', 'hr')
        cls.security = user('security', 'security_team')


class RoleServiceTests(RoleTestCase):
    def create(self, actor=None, **changes):
        details = {'kind': 'account', 'name': 'Auditor', 'scope': 'all', 'permissions': ['assets.view'], **changes}
        return create_role(actor=actor or self.admin, **details)

    def change(self, actor, code, **changes):
        present = Role.objects.get(pk=code)
        details = {name: getattr(present, name) for name in ('name', 'description', 'scope', 'permissions')}
        return update_role(actor=actor, code=code, **{**details, **changes})

    def test_a_new_role_works_at_once(self):
        auditor = user('auditor', self.create(permissions=['reports.create']).pk)
        self.assertTrue(can(auditor, 'reports.create'))
        self.assertFalse(can(auditor, 'assets.view'))
        self.change(self.admin, 'auditor', permissions=['assets.view'])
        auditor = User.objects.get(pk=auditor.pk)
        self.assertEqual((can(auditor, 'reports.create'), can(auditor, 'assets.view')), (False, True))

    def test_each_choice_includes_viewing(self):
        self.assertEqual(self.create(permissions=['assets.edit']).permissions, ['assets.view', 'assets.edit'])
        self.assertEqual(self.create(name='x', permissions=['reports.create']).permissions, ['reports.create'])

    def test_names_are_unique_and_may_be_in_any_language(self):
        self.assertEqual(self.create(name='নিরীক্ষক').pk, 'role')
        self.assertEqual(self.create(name='পরিদর্শক').pk, 'role_2')
        with self.assertRaisesMessage(ValidationError, 'Another role has this name.'):
            self.create(name='security TEAM')

    def test_refuses_unknown_and_installation_wide_permissions_in_teams(self):
        with self.assertRaises(ValidationError):
            self.create(permissions=['assets.destroy'])
        for code in ('users.manage', 'assets.retire', 'vulnerabilities.accept_risk'):
            with self.subTest(code=code), self.assertRaises(ValidationError):
                self.create(kind='team', permissions=[code])

    def test_nobody_creates_a_role_stronger_than_their_own(self):
        self.create(self.hr, permissions=['assets.view'])
        with self.assertRaises(ValidationError):
            self.create(self.hr, name='More', permissions=['assets.edit'])
        with self.assertRaises(PermissionDenied):
            self.create(self.security, name='Other')

    def test_nobody_raises_their_own_role(self):
        with self.assertRaises(ValidationError):
            self.change(self.hr, 'hr', permissions=['users.manage', 'roles.manage', 'settings.manage'])
        with self.assertRaises(PermissionDenied):
            self.change(self.hr, 'security_team', permissions=[])

    def test_only_own_work_cannot_become_all_records(self):
        role('lead', 'roles.manage', 'assets.view', scope='own')
        lead = user('lead', 'lead')
        self.create(lead, name='Reader', scope='own')
        with self.assertRaises(ValidationError):
            self.create(lead, name='Reader of all', scope='all')

    def test_super_admin_role_is_fixed(self):
        for action in (
            lambda: self.change(self.admin, 'super_admin'),
            lambda: delete_role(actor=self.admin, code='super_admin'),
        ):
            with self.assertRaises(PermissionDenied):
                action()

    def test_built_in_roles_can_change_but_not_be_renamed_or_deleted(self):
        self.change(self.admin, 'project_owner', permissions=['assets.view'])
        with self.assertRaises(ValidationError):
            self.change(self.admin, 'project_owner', name='Owner')
        with self.assertRaises(ValidationError):
            delete_role(actor=self.admin, code='project_owner')

    def test_only_unused_roles_are_deleted(self):
        team = Team.objects.create(team_name='t', team_type='software')
        role('used', kind='team')
        membership = Membership.objects.create(team=team, user=self.hr, role_id='used')
        for code in ('hr', 'used'):
            with self.subTest(code=code), self.assertRaisesMessage(ValidationError, 'in use'):
                delete_role(actor=self.admin, code=code)
        membership.delete()
        delete_role(actor=self.admin, code='used')
        self.assertFalse(Role.objects.filter(pk='used').exists())


class ManagingUsersTests(RoleTestCase):
    """ACC-8: nobody gives or takes over more access than they have."""

    def test_cannot_touch_someone_with_more_access(self):
        for target in (self.admin, self.security):
            for action in (
                lambda target: update_user(actor=self.hr, user_id=target.pk, changes={'is_active': False}),
                lambda target: reset_password(actor=self.hr, user_id=target.pk),
                lambda target: delete_user(actor=self.hr, user_id=target.pk),
            ):
                with self.subTest(target=target.username), self.assertRaises(PermissionDenied):
                    action(target)

    def test_cannot_give_a_stronger_role(self):
        for code in ('super_admin', 'security_team'):
            with self.subTest(code=code), self.assertRaises(PermissionDenied):
                update_user(actor=self.hr, user_id=self.hr.pk, changes={'role': Role.objects.get(pk=code)})
            with self.subTest(code=code), self.assertRaises(PermissionDenied):
                create_user(actor=self.hr, password='x', username=f'new-{code}', role=Role.objects.get(pk=code))

    def test_can_manage_people_with_the_same_or_less_access(self):
        weaker = role('reader', 'assets.view', scope='own')
        reader = create_user(actor=self.hr, password='x', username='reader', role=weaker)
        update_user(actor=self.hr, user_id=reader.pk, changes={'role': self.hr.role})
        reset_password(actor=self.hr, user_id=reader.pk)
        delete_user(actor=self.hr, user_id=reader.pk)

    def test_team_roles_of_the_target_count_too(self):
        role('reader', 'assets.view', scope='own')
        reader = user('reader', 'reader')
        self.assertTrue(may_manage(self.hr, reader))
        team = Team.objects.create(team_name='t', team_type='software')
        membership = Membership.objects.create(team=team, user=reader)
        self.assertTrue(may_manage(self.hr, reader))
        membership.role_id = 'team_leader'
        membership.save()
        self.assertFalse(may_manage(self.hr, reader))
        self.assertTrue(may_manage(self.admin, reader))

    def test_team_roles_are_not_account_roles(self):
        with self.assertRaises(ValidationError):
            update_user(actor=self.admin, user_id=self.hr.pk, changes={'role': Role.objects.get(pk='team_leader')})


class RolePageTests(RoleTestCase):
    def test_role_life_cycle(self):
        self.client.force_login(self.admin)
        roles = reverse('accounts:role_list')
        create = reverse('accounts:role_create', args=['account'])
        self.assertContains(self.client.get(create), 'Change severity')
        data = {'name': 'Auditor', 'scope': 'all', 'permissions': ['reports.create']}
        self.assertRedirects(self.client.post(create, data), roles)
        edit = reverse('accounts:role_edit', args=['auditor'])
        self.assertContains(self.client.get(edit), 'value="reports.create" id="reports.create" checked')
        self.assertRedirects(self.client.post(edit, {**data, 'permissions': []}), roles)
        self.assertEqual(Role.objects.get(pk='auditor').permissions, [])
        self.assertRedirects(self.client.post(reverse('accounts:role_delete', args=['auditor'])), roles)
        self.assertFalse(Role.objects.filter(pk='auditor').exists())

    def test_team_roles_offer_only_team_permissions(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('accounts:role_create', args=['team']))
        self.assertContains(response, 'teams.manage')
        self.assertNotContains(response, 'users.manage')
        self.assertEqual(self.client.get(reverse('accounts:role_create', args=['other'])).status_code, 404)

    def test_errors_are_shown(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('accounts:role_create', args=['account']), {'name': 'Security team'})
        self.assertContains(response, 'Another role has this name.')

    def test_others_see_only_what_they_may_give(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse('accounts:role_create', args=['account']))
        self.assertContains(response, 'value="assets.view"')
        self.assertNotContains(response, 'value="assets.edit"')
        self.assertEqual(self.client.get(reverse('accounts:role_edit', args=['security_team'])).status_code, 403)
        roles = self.client.get(reverse('accounts:user_create')).context['form'].fields['role'].queryset
        self.assertEqual([item.pk for item in roles], ['hr'])

    def test_user_page_of_someone_stronger_has_no_actions(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse('accounts:user_detail', args=[self.security.pk]))
        self.assertNotContains(response, reverse('accounts:user_reset_password', args=[self.security.pk]))
        for name in ('user_edit', 'user_delete'):
            url = reverse(f'accounts:{name}', args=[self.security.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403)
