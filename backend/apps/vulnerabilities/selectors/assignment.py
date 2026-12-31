"""Whom a user may assign work to (REM-2): members of the teams where they may assign, or anyone."""

from apps.accounts.selectors.users import active_users
from apps.teams.models import Membership, Team
from core.permissions import access_to

ASSIGN = 'vulnerabilities.assign'


def assignable_teams(user):
    return Team.objects.active().allowed(user, ASSIGN).order_by('team_name')


def assignable_users(user):
    if access_to(user, ASSIGN).everything:
        return active_users()
    members = Membership.objects.filter(team__in=assignable_teams(user))
    return active_users().filter(pk__in=members.values('user'))
