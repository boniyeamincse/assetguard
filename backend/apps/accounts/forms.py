from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.forms import UserCreationForm as DjangoUserCreationForm
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role
from apps.accounts.selectors.roles import account_roles, grantable
from apps.accounts.services.sign_in import clear_all_failures, is_limited
from apps.accounts.services.users import end_sessions
from apps.audit.services import record
from core.permissions import may_grant
from core.permissions.catalog import AREAS, PERMISSIONS

User = get_user_model()

MAX_PICTURE_SIZE = 5 * 1024 * 1024


class SignInForm(AuthenticationForm):
    error_messages = {**AuthenticationForm.error_messages, 'invalid_login': 'The sign-in details are not correct.'}

    def get_invalid_login_error(self):
        if is_limited(self.request, self.cleaned_data['username']):
            return forms.ValidationError('Too many failed sign-ins. Try again in 15 minutes.', code='limited')
        return super().get_invalid_login_error()


class UniqueEmailMixin:
    def clean_email(self):
        email = self.cleaned_data['email']
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Email already in use.')
        return email


class RoleChoiceMixin:
    """Offers only the roles this actor may give, and the one the user has now."""

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        keep = self.instance.role if self.instance.pk else None
        self.fields['role'].queryset = grantable(account_roles(), actor, keep=keep)
        self.fields['role'].empty_label = None


class EndDateMixin:
    def clean(self):
        cleaned_data = super().clean()
        end, role = cleaned_data.get('expires_on'), cleaned_data.get('role')
        if end and 'expires_on' in self.changed_data and end < timezone.localdate():
            self.add_error('expires_on', 'Choose today or a later day. To stop access now, deactivate the account.')
        elif end and role and role.is_super_admin:
            self.add_error('expires_on', 'A Super Admin account cannot have an end date.')
        return cleaned_data


def _end_date_input():
    return forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'})


class UserCreationForm(EndDateMixin, RoleChoiceMixin, UniqueEmailMixin, DjangoUserCreationForm):
    invite = forms.BooleanField(
        required=False,
        initial=True,
        label='Email an invitation, so that the person chooses the password',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={'class': 'form-control'}))
    first_name = forms.CharField(
        required=True, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        required=True, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    phone = forms.CharField(
        required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone Number'})
    )
    department = forms.CharField(
        required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Department'})
    )
    designation = forms.CharField(
        required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Designation/Title'})
    )

    class Meta:
        model = User
        fields = (
            'username',
            'email',
            'first_name',
            'last_name',
            'role',
            'phone',
            'department',
            'designation',
            'expires_on',
            'password1',
            'password2',
        )
        widgets = {'role': forms.Select(attrs={'class': 'form-select'}), 'expires_on': _end_date_input()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Username'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm Password'})
        if settings.EMAIL_ENABLED:
            self.fields['password1'].required = self.fields['password2'].required = False  # see clean()
        else:
            del self.fields['invite']

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('invite'):
            cleaned_data['password1'] = cleaned_data['password2'] = None
            return cleaned_data
        for name in ('password1', 'password2'):
            if not cleaned_data.get(name) and name not in self.errors:
                self.add_error(name, 'Enter a password, or choose to email an invitation.')
        return cleaned_data


class UserUpdateForm(EndDateMixin, RoleChoiceMixin, UniqueEmailMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = (
            'email',
            'first_name',
            'last_name',
            'role',
            'phone',
            'department',
            'designation',
            'expires_on',
            'is_active',
        )
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'expires_on': _end_date_input(),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class BulkUserForm(forms.Form):
    """One action for the users ticked on the list."""

    ACTIONS = {
        'activate': 'Activate',
        'deactivate': 'Deactivate',
        'sign_out': 'Sign out everywhere',
        'change_role': 'Change role to',
    }

    users = forms.ModelMultipleChoiceField(
        User.objects.all(), error_messages={'required': 'Tick at least one user first.'}
    )
    action = forms.ChoiceField(
        choices=[('', 'Choose an action'), *ACTIONS.items()], error_messages={'required': 'Choose an action.'}
    )
    role = forms.ModelChoiceField(Role.objects.none(), required=False)

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role'].queryset = grantable(account_roles(), actor)
        self.fields['role'].empty_label = 'Choose a role'
        for name in ('action', 'role'):
            self.fields[name].widget.attrs.update({'class': 'form-select form-select-sm w-auto', 'form': 'bulk'})

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('action') == 'change_role' and not cleaned_data.get('role') and 'role' not in self.errors:
            self.add_error('role', 'Choose the new role.')
        return cleaned_data


class ProfileForm(UniqueEmailMixin, forms.ModelForm):
    """What users may change about themselves."""

    current_password = forms.CharField(
        required=False,
        strip=False,
        help_text='Needed only to change your email.',
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone', 'department', 'designation', 'profile_picture')
        widgets = {'profile_picture': forms.FileInput(attrs={'accept': 'image/*'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].required = True
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_profile_picture(self):
        picture = self.cleaned_data['profile_picture']
        if 'profile_picture' in self.changed_data and picture and picture.size > MAX_PICTURE_SIZE:
            raise forms.ValidationError('The picture must be smaller than 5 MB.')
        return picture

    def clean(self):
        cleaned_data = super().clean()
        changes_email = 'email' in cleaned_data and 'email' in self.changed_data
        if changes_email and not self.instance.check_password(cleaned_data.get('current_password', '')):
            self.add_error('current_password', 'Enter your current password to change your email.')
        return cleaned_data

    def save(self, commit=True):
        names = [name for name in self.changed_data if name != 'current_password']
        old = {name: self.initial.get(name) for name in names}
        with transaction.atomic():
            user = super().save(commit)
            if names:
                new = {name: getattr(user, name) for name in names}
                record(user, 'user.updated', user, label=user.username, old=old, new=new)
        return user


class ChangePasswordForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'

    def clean_new_password1(self):
        password = self.cleaned_data['new_password1']
        if self.user.check_password(password):
            raise forms.ValidationError('Choose a password you are not using now.')
        return password

    def save(self, commit=True):
        self.user.must_change_password = False
        with transaction.atomic():
            record(self.user, 'user.password_changed', self.user, label=self.user.username)
            return super().save(commit)


class ForgotPasswordForm(forms.Form):
    email = forms.EmailField()


class ChoosePasswordForm(SetPasswordForm):
    """Choose a password with an emailed link."""

    def save(self, commit=True):
        self.user.must_change_password = False
        with transaction.atomic():
            user = super().save(commit)
            end_sessions(user)
            clear_all_failures(user.username)
            record(user, 'user.password_changed', user, label=user.username)
        return user


class RoleForm(forms.ModelForm):
    permissions = forms.MultipleChoiceField(required=False)

    class Meta:
        model = Role
        fields = ('name', 'description', 'scope', 'permissions')
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.TextInput(attrs={'class': 'form-control'}),
            'scope': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, actor, **kwargs):
        super().__init__(*args, **kwargs)
        kind, is_team_role = self.instance.kind, self.instance.is_team_role
        self.offered = [
            permission
            for permission in PERMISSIONS.values()
            if permission.code != 'audit.view'
            and (permission.in_teams or not is_team_role)
            and may_grant(actor, Role(kind=kind, permissions=[permission.code]))
        ]
        self.fields['permissions'].choices = [(permission.code, permission.label) for permission in self.offered]
        self.fields['name'].disabled = self.instance.is_system
        if is_team_role:
            del self.fields['scope']

    def clean(self):
        cleaned_data = super().clean()
        cleaned_data.setdefault('scope', Role.Scope.OWN)
        return cleaned_data

    def areas(self):
        """The permissions grouped for the page: area name, then each permission and whether it is chosen."""
        chosen = self['permissions'].value() or []
        groups = {}
        for permission in self.offered:
            groups.setdefault(AREAS[permission.area], []).append((permission, permission.code in chosen))
        return groups.items()
