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


class AssetChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, asset):
        address = asset.domain or asset.server_ip
        return f'{asset.asset_code} - {asset.asset_name}' + (f' ({address})' if address else '')


class MergeForm(forms.Form):
    target = AssetChoiceField(
        queryset=Asset.objects.none(),
        label='Asset to keep',
        empty_label='Choose an asset',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    confirm = forms.BooleanField(
        label='Both are the same machine or website. I understand that merging cannot be undone.',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    def __init__(self, *args, actor, source, **kwargs):
        super().__init__(*args, **kwargs)
        kept = Asset.objects.allowed(actor, 'assets.edit') & Asset.objects.allowed(actor, 'assets.view')
        self.fields['target'].queryset = kept.exclude(pk=source.pk).exclude(status='retired').order_by('asset_code')
