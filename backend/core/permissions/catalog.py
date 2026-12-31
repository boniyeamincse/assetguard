"""Every permission AssetGuard checks today.

Add a permission here in the same change that enforces it, so that roles never offer a choice without effect.
"""

from dataclasses import dataclass

SUPER_ADMIN = 'super_admin'  # the role that may do everything, whatever its stored permissions


@dataclass(frozen=True)
class Permission:
    code: str
    label: str
    scoped: bool = True  # depends on the record; otherwise it covers the whole installation
    in_teams: bool = True  # may be part of a team role

    @property
    def area(self):
        return self.code.split('.')[0]


AREAS = {
    'assets': 'Assets',
    'targets': 'Scan targets',
    'scans': 'Scans',
    'vulnerabilities': 'Vulnerabilities',
    'reports': 'Reports',
    'teams': 'Teams',
    'users': 'Users',
    'roles': 'Roles',
    'settings': 'Settings',
    'audit': 'Audit log',
}


def _installation(code, label):
    return Permission(code, label, scoped=False, in_teams=False)


PERMISSIONS = {
    permission.code: permission
    for permission in (
        Permission('assets.view', 'View assets'),
        _installation('assets.add', 'Add assets'),
        Permission('assets.edit', 'Edit assets'),
        Permission('assets.retire', 'Retire, merge and delete assets', in_teams=False),
        _installation('targets.view', 'View scan targets'),
        _installation('targets.add', 'Add and change scan targets'),
        _installation('targets.approve', 'Approve, reject and withdraw scan targets'),
        _installation('scans.view', 'View scans'),
        _installation('scans.run', 'Start and cancel scans'),
        Permission('vulnerabilities.view', 'View vulnerabilities'),
        Permission('vulnerabilities.view_evidence', 'View evidence files'),
        Permission('vulnerabilities.manage_evidence', 'Upload evidence and delete own uploads'),
        Permission('vulnerabilities.report', 'Report vulnerabilities by hand'),
        Permission('vulnerabilities.triage', 'Edit, triage, reject and close vulnerabilities'),
        Permission('vulnerabilities.change_severity', 'Change severity'),
        Permission('vulnerabilities.assign', 'Assign to people and teams'),
        Permission('vulnerabilities.work', 'Start and resolve work'),
        Permission('vulnerabilities.retest', 'Record retest results'),
        Permission('vulnerabilities.reopen', 'Reopen'),
        Permission('vulnerabilities.accept_risk', 'Accept a risk', in_teams=False),
        Permission('vulnerabilities.comment', 'Comment'),
        Permission('reports.create', 'Create reports and downloads'),
        Permission('teams.view', 'View teams'),
        _installation('teams.create', 'Create teams'),
        Permission('teams.manage', 'Edit teams, add and remove members'),
        Permission('teams.delete', 'Delete teams', in_teams=False),
        _installation('users.manage', 'Manage users'),
        _installation('roles.manage', 'Manage roles'),
        _installation('settings.manage', 'Change settings'),
        _installation('audit.view', 'View the audit log'),
    )
}


def complete(codes):
    """The codes in catalog order, with the view permission each area needs. Raises KeyError for unknown codes."""
    chosen = {PERMISSIONS[code].code for code in codes}
    chosen |= {f'{PERMISSIONS[code].area}.view' for code in chosen} & PERMISSIONS.keys()
    return [code for code in PERMISSIONS if code in chosen]
