"""Count sign-ins on every sign-in page, including the Django admin."""

from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from apps.accounts.services import sign_in


@receiver(user_login_failed)
def on_failure(sender, credentials, request=None, **kwargs):
    if request is not None and credentials.get('username'):
        sign_in.record_failure(request, credentials['username'])


@receiver(user_logged_in)
def on_success(sender, request, user, **kwargs):
    if request is not None:
        sign_in.clear_failures(request, user.username)
