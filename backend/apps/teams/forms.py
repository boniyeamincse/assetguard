from django import forms

from apps.accounts.selectors.roles import grantable, team_roles
from apps.accounts.selectors.users import active_users
from core.permissions import access_to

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
