from django import forms

from .models import Target


def _style(form):
    for field in form.fields.values():
        kinds = {forms.CheckboxInput: 'form-check-input', forms.Select: 'form-select'}
        field.widget.attrs.setdefault('class', kinds.get(type(field.widget), 'form-control'))


class TargetForm(forms.ModelForm):
    address = forms.CharField(
        max_length=300,
        label='Address',
        help_text='An IP address, a range such as 10.0.0.0/24, or a domain such as example.com.',
    )

    field_order = ['address', 'permission_note']

    class Meta:
        model = Target
        fields = [
            'permission_note',
            'include_subdomains',
            'include_resolved_ips',
            'allow_injection_tests',
            'max_requests_per_second',
            'scan_window_start',
            'scan_window_end',
        ]
        widgets = {
            'permission_note': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'scan_window_start': forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'class': 'form-control'}),
            'scan_window_end': forms.TimeInput(format='%H:%M', attrs={'type': 'time', 'class': 'form-control'}),
        }
        help_texts = {
            'permission_note': 'For example: our own server, or written permission from the owner on 3 May.',
            'include_subdomains': 'Domains only. Also scan names such as mail.example.com.',
            'include_resolved_ips': 'Domains only. The address may belong to a hosting company; make sure you may scan it.',
            'allow_injection_tests': 'Sends test input to forms and links. It can change data in a badly built website.',
            'max_requests_per_second': 'From 1 to 100. Lower is gentler on the scanned system.',
            'scan_window_start': 'Leave both times empty to allow scans at any time.',
            'scan_window_end': 'May be on the next day, for example 22:00 to 05:00.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['address'].initial = self.instance.value
        _style(self)

    @property
    def switches(self):
        return [self[name] for name in ('include_subdomains', 'include_resolved_ips', 'allow_injection_tests')]


class ImportForm(forms.Form):
    file = forms.FileField(label='CSV file', widget=forms.FileInput(attrs={'accept': '.csv,text/csv'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class ExclusionForm(forms.Form):
    address = forms.CharField(
        max_length=500,
        label='Never contact',
        help_text='An address, a range, a subdomain, or a web path such as /admin.',
    )
    reason = forms.CharField(max_length=200)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class ApprovalForm(forms.Form):
    seen = forms.CharField(widget=forms.HiddenInput)
    expires_on = forms.DateField(
        required=False,
        label='Valid until (optional)',
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
    )
    note = forms.CharField(
        required=False, max_length=500, label='Note', widget=forms.Textarea(attrs={'rows': 2, 'class': 'form-control'})
    )


class ReasonForm(forms.Form):
    note = forms.CharField(
        max_length=500, label='Reason', widget=forms.Textarea(attrs={'rows': 2, 'class': 'form-control'})
    )
