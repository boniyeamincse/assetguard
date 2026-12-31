"""Changes to teams and their members."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import Role
from apps.audit.services import differences, record
from core.permissions import access_to, may_grant, require

from .models import Membership, Team


def _get_team(actor, team_id, code):
    team = Team.objects.select_for_update().get(pk=team_id)
    require(actor, code, team)
    return team


def _require_team_role(actor, role, team):
    if not role.is_team_role:
        raise ValidationError('Choose a team role. Account roles are given on the user page.')
    if not may_grant(actor, role, team):
        raise PermissionDenied


def _record_member(actor, action, team, user, **values):
    record(actor, f'team.{action}', team, label=f'{user.username} in {team.team_name}', **values)


def _get_membership(actor, team_id, user_id):
    team = _get_team(actor, team_id, 'teams.manage')
    membership = Membership.objects.select_related('role', 'user').get(team=team, user_id=user_id)
    if not may_grant(actor, membership.role, team):
        raise PermissionDenied
    return membership


@transaction.atomic
def create_team(*, actor, members=(), **details):
    """Create a team. The creator leads it, unless they manage every team anyway."""
    require(actor, 'teams.create')
    team = Team.objects.create(**details)
    roles = {user.pk: Role.TEAM_MEMBER for user in members}
    if not access_to(actor, 'teams.manage').everything:
        roles[actor.pk] = Role.TEAM_LEADER
    # No ACC-8 check: a new team has no records, so these roles give access to nothing yet.
    Membership.objects.bulk_create(Membership(team=team, user_id=pk, role_id=role) for pk, role in roles.items())
    record(actor, 'team.created', team, new=details)
    for membership in team.memberships.select_related('user', 'role'):
        _record_member(actor, 'member_added', team, membership.user, new={'role': membership.role})
    return team


@transaction.atomic
def update_team(*, actor, team_id, changes):
    team = _get_team(actor, team_id, 'teams.manage')
    if changes.get('status', team.status) != team.status and not access_to(actor, 'teams.manage').everything:
        raise PermissionDenied  # a leader would lose the team and could not bring it back
    old, new = differences(team, changes)
    for field, value in changes.items():
        setattr(team, field, value)
    team.save()
    if new:
        record(actor, 'team.updated', team, old=old, new=new)
    return team


@transaction.atomic
def delete_team(*, actor, team_id):
    team = _get_team(actor, team_id, 'teams.delete')
    members = list(team.members.order_by('username').values_list('username', flat=True))
    record(actor, 'team.deleted', team, old={'members': members})
    team.delete()


@transaction.atomic
def add_members(*, actor, team_id, users, role):
    """Add people with one role. Present members keep the role they have. Returns who was added."""
    team = _get_team(actor, team_id, 'teams.manage')
    _require_team_role(actor, role, team)
    if not all(user.is_active and not user.has_expired for user in users):
        raise ValidationError('Only active users can join a team.')
    present = set(team.memberships.values_list('user_id', flat=True))
    added = [user for user in users if user.pk not in present]
    Membership.objects.bulk_create(Membership(team=team, user=user, role=role) for user in added)
    for user in added:
        _record_member(actor, 'member_added', team, user, new={'role': role})
    return added


@transaction.atomic
def change_member_role(*, actor, team_id, user_id, role):
    membership = _get_membership(actor, team_id, user_id)
    _require_team_role(actor, role, membership.team)
    old, membership.role = membership.role, role
    membership.save(update_fields=['role'])
    if old != role:
        _record_member(
            actor, 'member_role_changed', membership.team, membership.user, old={'role': old}, new={'role': role}
        )
    return membership


@transaction.atomic
def remove_member(*, actor, team_id, user_id):
    membership = _get_membership(actor, team_id, user_id)
    membership.delete()
    _record_member(actor, 'member_removed', membership.team, membership.user, old={'role': membership.role})
    return membership
