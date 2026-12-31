"""Changes to user accounts."""

import secrets

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.selectors.users import active_super_admins
from apps.accounts.services.sign_in import clear_all_failures

User = get_user_model()


def _require_another_super_admin(user_id):
    """Refuse when this user is the last active Super Admin.

    Locks every active Super Admin, so two requests cannot remove each other's.
    """
    remaining = set(active_super_admins().select_for_update().order_by('pk').values_list('pk', flat=True))
    if remaining == {user_id}:
        raise ValidationError('At least one active Super Admin must remain.')


def _end_sessions(user):
    sessions = Session.objects.filter(expire_date__gt=timezone.now())
    ended = [session.pk for session in sessions.iterator() if session.get_decoded().get(SESSION_KEY) == str(user.pk)]
    Session.objects.filter(pk__in=ended).delete()


@transaction.atomic
def update_user(*, user_id, changes):
    """Apply changes to a user. Deactivation also ends the user's sessions."""
    loses_role = changes.get('role', User.SUPER_ADMIN) != User.SUPER_ADMIN
    deactivated = changes.get('is_active') is False
    if loses_role or deactivated:
        _require_another_super_admin(user_id)

    user = User.objects.select_for_update().get(pk=user_id)
    for field, value in changes.items():
        setattr(user, field, value)
    if loses_role:
        user.is_superuser = False  # otherwise the role would have no effect
    user.save()
    if deactivated:
        _end_sessions(user)
    return user


@transaction.atomic
def reset_password(*, user_id):
    """Give the user a temporary password and return it. It is not stored in readable form."""
    user = User.objects.select_for_update().get(pk=user_id)
    password = secrets.token_urlsafe(12)
    user.set_password(password)
    user.must_change_password = True
    user.save(update_fields=['password', 'must_change_password', 'updated_at'])
    _end_sessions(user)
    clear_all_failures(user.username)
    return password


@transaction.atomic
def delete_user(*, user_id):
    _require_another_super_admin(user_id)
    User.objects.get(pk=user_id).delete()
