from django import forms

from apps.accounts.models import Role
from apps.accounts.selectors.roles import grantable, team_roles
from apps.accounts.selectors.users import active_users
from core.permissions import access_to, may_grant

from . import services
from .models import Team


class PeopleField(forms.ModelMultipleChoiceField):
    widget = forms.CheckboxSelectMultiple

    def label_from_instance(self, user):
        return f'{user.get_full_name() or user.username} (@{user.username})'


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ('team_name', 'team_type', 'description', 'status')
        widgets = {
            'team_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter team name'}),
            'team_type': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(
                attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Team Description'}
            ),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and not access_to(actor, 'teams.manage').everything:
            del self.fields['status']


class TeamCreateForm(TeamForm):
    members = PeopleField(queryset=None, required=False, label='Team Members')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['members'].queryset = active_users()


class RoleInTeamForm(forms.Form):
    """A team role that this actor may give in this team."""

    role = forms.ModelChoiceField(
        queryset=None, empty_label=None, widget=forms.Select(attrs={'class': 'form-select form-select-sm'})
    )

    def __init__(self, *args, actor, team, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role'].queryset = grantable(team_roles(), actor, team).order_by('-created_at')


class AddMembersForm(RoleInTeamForm):
    users = PeopleField(queryset=None, label='People')

    def __init__(self, *args, team, **kwargs):
        super().__init__(*args, team=team, **kwargs)
        self.fields['users'].queryset = active_users().exclude(memberships__team=team)


class NewUserTeamsForm(forms.Form):
    """Put a new user into teams at once. Shown on the page for a new user."""

    page_template = 'teams/_new_user_section.html'

    teams = forms.ModelMultipleChoiceField(
        queryset=None, required=False, widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'})
    )
    role = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label=None,
        initial=Role.TEAM_MEMBER,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, data=None, *, actor):
        super().__init__(data, prefix='teams')
        self.actor = actor
        self.fields['teams'].queryset = Team.objects.allowed(actor, 'teams.manage').active().order_by('team_name')
        self.fields['role'].queryset = team_roles()

    def is_useful(self):
        return self.fields['teams'].queryset.exists()

    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get('role')
        teams = cleaned_data.get('teams') or ()
        if teams and not role and 'role' not in self.errors:
            self.add_error('role', 'Choose a role for these teams.')
        for team in teams if role else ():
            if not may_grant(self.actor, role, team):
                self.add_error('role', f'You may not give this role in {team.team_name}.')
        return cleaned_data

    def save(self, actor, user):
        for team in self.cleaned_data['teams']:
            services.add_members(actor=actor, team_id=team.pk, users=[user], role=self.cleaned_data['role'])
