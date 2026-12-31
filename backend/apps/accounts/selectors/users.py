from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import Role
from core.permissions.catalog import SUPER_ADMIN

User = get_user_model()


UNUSED_DAYS = 90


def _usable():
    """Accounts that can sign in today."""
    return Q(is_active=True) & (Q(expires_on=None) | Q(expires_on__gte=timezone.localdate()))


def active_users():
    return User.objects.filter(_usable()).order_by('first_name', 'username')


def active_super_admins():
    return User.objects.filter(Q(is_superuser=True) | Q(role_id=SUPER_ADMIN), is_active=True)


def active_users_with(code):
    """Active users whose account role gives this permission for all records."""
    roles = Role.objects.filter(scope=Role.Scope.ALL, permissions__contains=[code])
    return User.objects.filter(Q(role__in=roles) | Q(pk__in=active_super_admins())).filter(_usable())


def find_user(name):
    """The user with this email, in any case, or this username."""
    if not name:
        return None
    return User.objects.filter(email__iexact=name).first() or User.objects.filter(username=name).first()


# The states offered as filters on the user list.
STATES = {
    'active': 'Active',
    'inactive': 'Inactive',
    'expired': 'Expired',
    'temporary': 'Temporary password',
    'invited': 'Invited',
    'never': 'Never signed in',
    'unused': f'Unused for {UNUSED_DAYS} days',
}


def _in_state():
    usable, long_ago = _usable(), timezone.now() - timedelta(days=UNUSED_DAYS)
    return {
        'active': usable,
        'inactive': Q(is_active=False),
        'expired': Q(is_active=True, expires_on__lt=timezone.localdate()),
        'temporary': usable & Q(must_change_password=True),
        'invited': usable & Q(password__startswith=UNUSABLE_PASSWORD_PREFIX),
        'never': usable & Q(last_login=None),
        'unused': usable & (Q(last_login__lt=long_ago) | Q(last_login=None, created_at__lt=long_ago)),
    }


def count_users():
    """The number of all users, and of the users in each state."""
    return User.objects.aggregate(total=Count('pk'), **{name: Count('pk', filter=q) for name, q in _in_state().items()})


def departments():
    return User.objects.exclude(department='').order_by('department').values_list('department', flat=True).distinct()


def search_users(search='', role='', active='', department=''):
    """Users for the admin list with their teams, newest first. Empty filters are ignored."""
    queryset = (
        User.objects.select_related('role')
        .prefetch_related('memberships__role', 'memberships__team')
        .order_by('-created_at', '-pk')
    )
    if search:
        queryset = queryset.filter(
            Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
        )
    if role:
        queryset = queryset.filter(role_id=role)
    if active in STATES:
        queryset = queryset.filter(_in_state()[active])
    if department:
        queryset = queryset.filter(department=department)
    return queryset
