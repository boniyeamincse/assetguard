from django import forms

from .actions import ACTIONS


class AuditFilterForm(forms.Form):
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Person or record', 'aria-label': 'Search log'}
        ),
    )
    user = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username', 'aria-label': 'Username'}),
    )
    record = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': 'Record or ID', 'aria-label': 'Record or ID'}
        ),
    )
    action = forms.ChoiceField(
        required=False,
        choices=[('', 'All actions'), *ACTIONS.items()],
        widget=forms.Select(attrs={'class': 'form-select', 'aria-label': 'Action'}),
    )
    start = forms.DateField(
        required=False, label='From', widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    end = forms.DateField(
        required=False, label='To', widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
