"""Limit repeated failed sign-ins.

The limit for one account from one address is low. The limit for one account or
one address alone is higher, so an attacker cannot easily lock somebody out and
people who share an address do not block each other.
"""

from datetime import timedelta

from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.accounts.models import SignInFailure
from apps.accounts.selectors.users import find_user
from core.utilities import client_address

WINDOW = timedelta(minutes=15)
PAIR_LIMIT = 5
WIDE_LIMIT = 50


def _account_key(name):
    user = find_user(name)
    text = f'user:{user.pk}' if user else f'unknown:{name.casefold()}'
    return salted_hmac('accounts.sign_in', text, algorithm='sha256').hexdigest()


def is_limited(request, name):
    recent = SignInFailure.objects.filter(created_at__gt=timezone.now() - WINDOW)
    by_account = recent.filter(account=_account_key(name))
    address = client_address(request)
    return (
        by_account.filter(address=address).count() >= PAIR_LIMIT
        or by_account.count() >= WIDE_LIMIT
        or (address is not None and recent.filter(address=address).count() >= WIDE_LIMIT)
    )


def record_failure(request, name):
    """Count a failure. Refused attempts do not count, so the limit always ends. Returns whether it counted."""
    if is_limited(request, name):
        return False
    SignInFailure.objects.filter(created_at__lte=timezone.now() - WINDOW).delete()
    SignInFailure.objects.create(account=_account_key(name), address=client_address(request))
    return True


def clear_all_failures(name):
    SignInFailure.objects.filter(account=_account_key(name)).delete()


def clear_failures(request, name):
    SignInFailure.objects.filter(account=_account_key(name), address=client_address(request)).delete()
