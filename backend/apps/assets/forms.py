from django import forms

from apps.accounts.selectors.users import active_users
from apps.teams.models import Team
from core.forms import limit_choices

from .models import Asset


class AssetForm(forms.ModelForm):
    class Meta:
        model = Asset
        fields = [
            'asset_name',
            'domain',
            'request_id',
            'asset_type',
            'description',
            'business_owner',
            'project_owner',
            'software_team',
            'security_team',
            'technology_stack',
            'production_url',
            'staging_url',
            'repository_url',
            'server_ip',
            'database_name',
            'criticality',
            'status',
        ]

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        limit_choices(self, 'project_owner', active_users())
        for name in ('software_team', 'security_team'):
            limit_choices(self, name, Team.objects.allowed(actor, 'teams.view'))
