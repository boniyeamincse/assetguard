from django.conf import settings
from django.contrib import messages
from django.contrib.auth.password_validation import password_validators_help_texts
from django.contrib.auth.views import PasswordResetConfirmView
from django.http import Http404
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView

from apps.accounts.forms import ChoosePasswordForm, ForgotPasswordForm
from apps.accounts.selectors.users import active_users
from apps.accounts.services.password_links import request_password_link


class ForgotPasswordView(FormView):
    form_class = ForgotPasswordForm
    template_name = 'accounts/forgot_password.html'
    success_url = reverse_lazy('accounts:forgot_password_sent')

    def dispatch(self, request, *args, **kwargs):
        if not settings.EMAIL_ENABLED:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        request_password_link(form.cleaned_data['email'])
        return super().form_valid(form)


class ForgotPasswordSentView(TemplateView):
    template_name = 'accounts/forgot_password_sent.html'


class ChoosePasswordView(PasswordResetConfirmView):
    """Where the emailed link leads. Django checks it and keeps it out of the address of the page."""

    form_class = ChoosePasswordForm
    template_name = 'accounts/choose_password.html'
    success_url = reverse_lazy('accounts:login')
    extra_context = {'password_rules': password_validators_help_texts()}

    def get_user(self, uidb64):
        user = super().get_user(uidb64)
        return user if user is not None and active_users().filter(pk=user.pk).exists() else None

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Your password is saved. You can sign in now.')
        return response
