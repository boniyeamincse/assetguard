"""Who may do what. The only place that decides it.

A person's access is the sum of two parts:

- their account role, for all records or only for their own work
- their role in each active team, for the records of that team
"""

from dataclasses import dataclass

from django.core.exceptions import PermissionDenied

from .catalog import PERMISSIONS, SUPER_ADMIN


@dataclass(frozen=True)
class Access:
    """The records one permission reaches."""

    everything: bool = False
    own: bool = False
    teams: frozenset = frozenset()

    def __bool__(self):
        return self.everything or self.own or bool(self.teams)


def access_to(user, code):
    permission = PERMISSIONS[code]  # a misspelled code must fail, not deny silently
    if not user.is_active:  # also covers signed-out users
        return Access()
    if user.is_super_admin():
        return Access(everything=True)
    if code == 'audit.view':
        return Access()  # Older custom roles may still have this code.
    granted = code in user.role.permissions
    everything = granted and (user.role.covers_all or not permission.scoped)
    teams = [pk for pk, codes in user.team_permissions.items() if code in codes] if permission.in_teams else []
    return Access(everything=everything, own=granted and not everything, teams=frozenset(teams))


def can(user, code, obj=None):
    """Whether the user may do this to this record or, without a record, to at least one."""
    access = access_to(user, code)
    if obj is None or access.everything or not access:
        return bool(access)
    return type(obj).objects.allowed(user, code).filter(pk=obj.pk).exists()


def require(user, code, obj=None):
    if not can(user, code, obj):
        raise PermissionDenied


def may_grant(actor, role, team=None):
    """Whether the actor has everything this role gives (ACC-8).

    Checked before giving, changing or taking away a role, and before touching the account of someone who has it.
    """
    if actor.is_super_admin():
        return True
    if role.pk == SUPER_ADMIN:
        return False
    accesses = [access_to(actor, code) for code in role.permissions]
    if role.is_team_role:
        return all(access.everything or (team is not None and team.pk in access.teams) for access in accesses)
    return all(access.everything or (access.own and not role.covers_all) for access in accesses)
