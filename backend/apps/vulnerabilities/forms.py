from django import forms

from apps.assets.models import Asset
from core.forms import limit_choices
from core.permissions import can

from .models import RetestResult, Vulnerability
from .selectors.assignment import assignable_teams, assignable_users


class VulnerabilityForm(forms.ModelForm):
    """Leaves out the fields this user may not change."""

    class Meta:
        model = Vulnerability
        fields = [
            'asset',
            'title',
            'description',
            'bug_type',
            'severity',
            'priority',
            'cvss_score',
            'affected_url',
            'affected_parameter',
            'steps_to_reproduce',
            'impact',
            'recommendation',
            'due_date',
            'assigned_to',
            'assigned_team',
        ]

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        present = self.instance if self.instance.pk else None
        limit_choices(self, 'asset', Asset.objects.allowed(actor, 'vulnerabilities.report'))
        if can(actor, 'vulnerabilities.assign', present):
            limit_choices(self, 'assigned_to', assignable_users(actor))
            limit_choices(self, 'assigned_team', assignable_teams(actor))
        else:
            del self.fields['assigned_to'], self.fields['assigned_team']
        if present and not can(actor, 'vulnerabilities.change_severity', present):
            del self.fields['severity'], self.fields['cvss_score']


class AssetVulnerabilityForm(VulnerabilityForm):
    class Meta(VulnerabilityForm.Meta):
        widgets = {'asset': forms.HiddenInput()}


class AssignForm(forms.Form):
    assigned_to = forms.ModelChoiceField(queryset=None, required=False)
    assigned_team = forms.ModelChoiceField(queryset=None, required=False)

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = assignable_users(actor)
        self.fields['assigned_team'].queryset = assignable_teams(actor)


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=Vulnerability.STATUS_CHOICES)
    reason = forms.CharField(required=False)
    risk_accepted_until = forms.DateField(required=False)


class ReasonForm(forms.Form):
    reason = forms.CharField()


class ResolveForm(forms.Form):
    resolution_note = forms.CharField(required=False)
    retest = forms.BooleanField(required=False)


class RetestForm(forms.Form):
    result = forms.ChoiceField(choices=RetestResult.RESULT_CHOICES)
    note = forms.CharField(required=False)


class EvidenceForm(forms.Form):
    file = forms.FileField(max_length=255)
