"""Count and record sign-ins on every sign-in page, including the Django admin."""

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from apps.accounts.selectors.users import find_user
from apps.accounts.services import sign_in
from apps.audit.services import record


@receiver(user_login_failed)
def on_failure(sender, credentials, request=None, **kwargs):
    name = credentials.get('username')
    if request is not None and name and sign_in.record_failure(request, name):
        user = find_user(name)
        # Not the typed text: people type their password there by mistake (AUD-2).
        record(None, 'user.sign_in_failed', user, label=user.username if user else 'Unknown account')


@receiver(user_logged_in)
def on_success(sender, request, user, **kwargs):
    if request is not None:
        sign_in.clear_failures(request, user.username)
    record(user, 'user.signed_in', user, label=user.username)


@receiver(user_logged_out)
def on_sign_out(sender, request, user, **kwargs):
    if user is not None:
        record(user, 'user.signed_out', user, label=user.username)
