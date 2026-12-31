from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import password_validators_help_texts
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from apps.accounts.forms import ChangePasswordForm, ProfileForm

User = get_user_model()


@login_required
def profile(request):
    # A separate copy: a refused form must not change request.user, which the page also shows.
    user = User.objects.get(pk=request.user.pk)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile updated successfully!')
        return redirect('accounts:profile')
    return render(request, 'accounts/profile.html', {'form': form})


class ChangePasswordView(SuccessMessageMixin, PasswordChangeView):
    """Change one's own password. Other sessions of the user end."""

    form_class = ChangePasswordForm
    template_name = 'accounts/change_password.html'
    success_url = reverse_lazy('accounts:profile')
    success_message = 'Password changed successfully!'
    extra_context = {'password_rules': password_validators_help_texts()}
