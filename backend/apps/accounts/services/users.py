"""Changes to user accounts."""

import secrets

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.selectors.users import active_super_admins
from apps.accounts.services.sign_in import clear_all_failures
from apps.audit.services import differences, record
from core.permissions import can, may_grant, require

User = get_user_model()


def may_manage(actor, user):
    """Whether the actor may change this account: only when they have all the access it has (ACC-8, ACC-9)."""
    if not can(actor, 'users.manage'):
        return False
    if user.is_super_admin():
        return actor.is_super_admin()
    # .all() uses the memberships that search_users() has already loaded.
    return may_grant(actor, user.role) and all(
        may_grant(actor, item.role, item.team) for item in user.memberships.all()
    )


def get_for_change(actor, user_id):
    user = User.objects.select_for_update().get(pk=user_id)
    if not may_manage(actor, user):
        raise PermissionDenied
    return user


def _lock_super_admins():
    """The active Super Admins, locked so that two requests cannot remove each other's."""
    return set(active_super_admins().select_for_update().order_by('pk').values_list('pk', flat=True))


def _require_another_super_admin(super_admins, user):
    if super_admins == {user.pk}:
        raise ValidationError('At least one active Super Admin must remain.')


def _check_end_date(user, changed):
    if changed and user.has_expired:
        raise ValidationError('The end date is in the past. To stop access now, deactivate the account.')
    if user.expires_on and user.is_super_admin():
        raise ValidationError('A Super Admin account cannot have an end date.')


def end_sessions(user):
    sessions = Session.objects.filter(expire_date__gt=timezone.now())
    ended = [session.pk for session in sessions.iterator() if session.get_decoded().get(SESSION_KEY) == str(user.pk)]
    Session.objects.filter(pk__in=ended).delete()


def _require_account_role(actor, role):
    if role.is_team_role:
        raise ValidationError('Choose an account role. Team roles are given on the team page.')
    if not may_grant(actor, role):
        raise PermissionDenied


@transaction.atomic
def create_user(*, actor, password, **details):
    """Create an account. The user must replace the password after signing in.

    Without a password nobody can sign in until the user chooses one with an emailed link.
    """
    require(actor, 'users.manage')
    user = User(**details, must_change_password=password is not None)
    _require_account_role(actor, user.role)
    _check_end_date(user, changed=True)
    user.set_password(password)
    user.save()
    record(
        actor, 'user.created', user, label=user.username, new={name: value for name, value in details.items() if value}
    )
    return user


def _record_changes(actor, user, old, new):
    """One entry for each kind of change, so that role and status changes are easy to find."""
    kinds = {'role': 'user.role_changed', 'is_active': 'user.activated' if new.get('is_active') else 'user.deactivated'}
    for field, action in kinds.items():
        if field in new:
            record(actor, action, user, label=user.username, old={field: old.pop(field)}, new={field: new.pop(field)})
    if new:
        record(actor, 'user.updated', user, label=user.username, old=old, new=new)


@transaction.atomic
def update_user(*, actor, user_id, changes):
    """Apply changes to a user. Deactivation also ends the user's sessions."""
    role = changes.get('role')
    loses_role = role is not None and not role.is_super_admin
    deactivated = changes.get('is_active') is False
    super_admins = _lock_super_admins() if loses_role or deactivated else set()

    user = get_for_change(actor, user_id)
    if role is not None and role != user.role:
        _require_account_role(actor, role)
    _require_another_super_admin(super_admins, user)
    old, new = differences(user, changes)
    for field, value in changes.items():
        setattr(user, field, value)
    if loses_role:
        user.is_superuser = False  # otherwise the role would have no effect
    _check_end_date(user, changed='expires_on' in new)
    user.save()
    _record_changes(actor, user, old, new)
    if deactivated:
        end_sessions(user)
    return user


@transaction.atomic
def reset_password(*, actor, user_id):
    """Give the user a temporary password and return it. It is not stored in readable form."""
    user = get_for_change(actor, user_id)
    password = secrets.token_urlsafe(12)
    user.set_password(password)
    user.must_change_password = True
    user.save(update_fields=['password', 'must_change_password', 'updated_at'])
    end_sessions(user)
    clear_all_failures(user.username)
    record(actor, 'user.password_reset', user, label=user.username)
    return password


@transaction.atomic
def sign_out_user(*, actor, user_id):
    """End every session of the user. They can sign in again."""
    user = get_for_change(actor, user_id)
    end_sessions(user)
    record(actor, 'user.sessions_ended', user, label=user.username)


def change_many(*, actor, users, change):
    """Call change(user_id) for each user. One refusal does not stop the others.

    The actor's own account is left out, so that nobody shuts themselves out by ticking every user.
    Returns the number of changed users and the reason for each refused one, by username.
    """
    require(actor, 'users.manage')
    refused = {}
    for user in users:
        if user == actor:
            refused[user.username] = 'Change your own account on its own page.'
            continue
        try:
            change(user.pk)
        except PermissionDenied:
            refused[user.username] = 'This user has access that you do not have.'
        except ValidationError as error:
            refused[user.username] = error.message
    return len(users) - len(refused), refused


@transaction.atomic
def delete_user(*, actor, user_id):
    super_admins = _lock_super_admins()
    user = get_for_change(actor, user_id)
    _require_another_super_admin(super_admins, user)
    record(
        actor,
        'user.deleted',
        user,
        label=user.username,
        old={'name': user.get_full_name(), 'email': user.email, 'role': user.role},
    )
    user.delete()
