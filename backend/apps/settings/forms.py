from functools import lru_cache
from zoneinfo import available_timezones

from django import forms


@lru_cache(maxsize=1)
def zones():
    return [(name, name) for name in sorted(available_timezones())]


class SettingsForm(forms.Form):
    app_name = forms.CharField(label='Application name', max_length=100)
    app_version = forms.CharField(label='Application version', max_length=40)
    organization = forms.CharField(required=False, max_length=150)
    support_email = forms.EmailField(required=False)
    time_zone = forms.ChoiceField(choices=zones)
    sla_critical_days = forms.IntegerField(label='Critical', min_value=1, max_value=36500)
    sla_high_days = forms.IntegerField(label='High', min_value=1, max_value=36500)
    sla_medium_days = forms.IntegerField(label='Medium', min_value=1, max_value=36500)
    sla_low_days = forms.IntegerField(label='Low', min_value=1, max_value=36500)
    evidence_mb = forms.IntegerField(label='Evidence limit per file (MB)', min_value=1, max_value=5)
    audit_retention_days = forms.IntegerField(label='Audit retention (days)', min_value=365, max_value=365000)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-select' if isinstance(field, forms.ChoiceField) else 'form-control'
