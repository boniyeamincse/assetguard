from django.db import migrations

# code, name, kind, scope, description, permissions
ROLES = [
    ('super_admin', 'Super Admin', 'account', 'all', 'Everything, including users, roles and settings', []),
    (
        'security_team', 'Security Team', 'account', 'all',
        'Reports, triages, assigns and retests all vulnerabilities',
        [
            'assets.view', 'assets.add', 'assets.edit',
            'vulnerabilities.view', 'vulnerabilities.view_evidence', 'vulnerabilities.manage_evidence',
            'vulnerabilities.report', 'vulnerabilities.triage', 'vulnerabilities.change_severity',
            'vulnerabilities.assign', 'vulnerabilities.work', 'vulnerabilities.retest', 'vulnerabilities.reopen',
            'vulnerabilities.comment',
            'reports.create', 'teams.view', 'teams.create',
        ],
    ),
    (
        'software_team', 'Software Team', 'account', 'own',
        'Fixes the vulnerabilities assigned to them',
        [
            'assets.view',
            'vulnerabilities.view', 'vulnerabilities.view_evidence', 'vulnerabilities.manage_evidence',
            'vulnerabilities.work', 'vulnerabilities.comment',
            'reports.create', 'teams.view', 'teams.create',
        ],
    ),
    (
        'project_owner', 'Project Owner', 'account', 'own',
        'Follows the vulnerabilities of the assets they own',
        [
            'assets.view',
            'vulnerabilities.view', 'vulnerabilities.view_evidence', 'vulnerabilities.reopen',
            'vulnerabilities.comment',
            'reports.create', 'teams.view', 'teams.create',
        ],
    ),
    (
        'management_viewer', 'Management Viewer', 'account', 'all',
        'Reads everything except evidence, and changes nothing',
        ['assets.view', 'vulnerabilities.view', 'reports.create', 'teams.view'],
    ),
    (
        'team_leader', 'Team Leader', 'team', 'own',
        'Manages the members of the team and assigns its work',
        [
            'assets.view',
            'vulnerabilities.view', 'vulnerabilities.view_evidence', 'vulnerabilities.manage_evidence',
            'vulnerabilities.assign', 'vulnerabilities.comment',
            'reports.create', 'teams.view', 'teams.manage',
        ],
    ),
    ('team_member', 'Team Member', 'team', 'own', 'Sees the team and its assets', ['assets.view', 'teams.view']),
]


def create_roles(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    for code, name, kind, scope, description, permissions in ROLES:
        Role.objects.create(
            code=code, name=name, kind=kind, scope=scope, description=description, permissions=permissions,
            is_system=True,
        )


def give_unknown_roles_least_access(apps, schema_editor):
    # The next migration links each user to a role, so every value must be one of them.
    known = [code for code, _, kind, *_ in ROLES if kind == 'account']
    apps.get_model('accounts', 'User').objects.exclude(role__in=known).update(role='software_team')


def delete_roles(apps, schema_editor):
    apps.get_model('accounts', 'Role').objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0007_role'),
    ]

    operations = [
        migrations.RunPython(create_roles, delete_roles),
        migrations.RunPython(give_unknown_roles_least_access, migrations.RunPython.noop),
    ]
