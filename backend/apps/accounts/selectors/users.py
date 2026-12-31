from django.contrib.auth import get_user_model
from django.db.models import Count, Q

from apps.accounts.models import Role
from core.permissions.catalog import SUPER_ADMIN

User = get_user_model()


def active_users():
    return User.objects.filter(is_active=True).order_by('first_name', 'username')


def active_super_admins():
    return User.objects.filter(Q(is_superuser=True) | Q(role_id=SUPER_ADMIN), is_active=True)


def active_users_with(code):
    """Active users whose account role gives this permission for all records."""
    roles = Role.objects.filter(scope=Role.Scope.ALL, permissions__contains=[code])
    return User.objects.filter(Q(role__in=roles) | Q(pk__in=active_super_admins()), is_active=True)


def find_user(name):
    """The user with this email, in any case, or this username."""
    if not name:
        return None
    return User.objects.filter(email__iexact=name).first() or User.objects.filter(username=name).first()


# The states offered as filters on the user list.
STATES = {
    'active': Q(is_active=True),
    'inactive': Q(is_active=False),
    'temporary': Q(is_active=True, must_change_password=True),
    'never': Q(is_active=True, last_login=None),
}


def count_users():
    """The number of all users, and of the users in each state."""
    return User.objects.aggregate(total=Count('pk'), **{name: Count('pk', filter=q) for name, q in STATES.items()})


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
        queryset = queryset.filter(STATES[active])
    if department:
        queryset = queryset.filter(department=department)
    return queryset
