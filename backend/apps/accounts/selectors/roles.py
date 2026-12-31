from django.db.models import Count

from apps.accounts.models import Role
from core.permissions import may_grant


def account_roles():
    return Role.objects.filter(kind=Role.Kind.ACCOUNT)


def team_roles():
    return Role.objects.filter(kind=Role.Kind.TEAM)


def roles_with_use():
    """All roles with ``use``: how many accounts or team members have each."""
    return Role.objects.annotate(use=Count('users', distinct=True) + Count('memberships', distinct=True))


def grantable(roles, actor, team=None, keep=None):
    """The roles this actor may give. ``keep`` stays in the list, so that a form can show the present role."""
    codes = [role.pk for role in roles if role == keep or may_grant(actor, role, team)]
    return roles.filter(pk__in=codes)
