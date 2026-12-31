from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.forms import UserCreationForm as DjangoUserCreationForm

from apps.accounts.services.sign_in import is_limited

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


class UserCreationForm(UniqueEmailMixin, DjangoUserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={'class': 'form-control'}))
    first_name = forms.CharField(
        required=True, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        required=True, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'})
    )
    role = forms.ChoiceField(choices=User.ROLE_CHOICES, widget=forms.Select(attrs={'class': 'form-control'}))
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
            'password1',
            'password2',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Username'})
        self.fields['password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Password'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm Password'})


class UserUpdateForm(UniqueEmailMixin, forms.ModelForm):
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
            'is_active',
        )
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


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
        return super().save(commit)
