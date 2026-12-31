"""Changes to roles. Nobody can put more into a role than they have themselves (ACC-8)."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import Role
from apps.audit.services import record
from core.permissions import may_grant, require
from core.permissions.catalog import PERMISSIONS, complete


def _set_permissions(role, codes):
    if 'audit.view' in codes:
        raise ValidationError('Only Super Admins can view the audit log.')
    unknown = set(codes) - PERMISSIONS.keys()
    if unknown:
        raise ValidationError(f'Unknown permissions: {", ".join(sorted(unknown))}')
    if role.is_team_role:
        role.scope = Role.Scope.OWN
        outside = [code for code in codes if not PERMISSIONS[code].in_teams]
        if outside:
            raise ValidationError(f'Not possible in a team role: {", ".join(sorted(outside))}')
    role.permissions = complete(codes)


def _unused_code(name):
    base = slugify(name).replace('-', '_')[:40] or 'role'
    code, number = base, 1
    while Role.objects.filter(pk=code).exists():
        number += 1
        code = f'{base}_{number}'
    return code


def _get_for_change(actor, code):
    require(actor, 'roles.manage')
    role = Role.objects.select_for_update().get(pk=code)
    if role.is_super_admin or not may_grant(actor, role):
        raise PermissionDenied
    return role


def _values(role):
    return {name: getattr(role, name) for name in ('name', 'description', 'scope', 'permissions')}


def _save(actor, role):
    if not may_grant(actor, role):
        raise ValidationError('You cannot give a role more access than you have.')
    role.full_clean()
    role.save()
    return role


@transaction.atomic
def create_role(*, actor, kind, name, description='', scope=Role.Scope.OWN, permissions=()):
    require(actor, 'roles.manage')
    role = Role(code=_unused_code(name), kind=kind, name=name, description=description, scope=scope)
    _set_permissions(role, permissions)
    _save(actor, role)
    record(actor, 'role.created', role, label=role.name, new=_values(role))
    return role


@transaction.atomic
def update_role(*, actor, code, name, description, scope, permissions):
    """Change a role for everyone who has it, from their next page on."""
    role = _get_for_change(actor, code)
    if role.is_system and name != role.name:
        raise ValidationError('A built-in role cannot be renamed.')
    before = _values(role)
    role.name, role.description, role.scope = name, description, scope
    _set_permissions(role, permissions)
    _save(actor, role)
    new = {name: value for name, value in _values(role).items() if value != before[name]}
    if new:
        record(actor, 'role.updated', role, label=role.name, old={name: before[name] for name in new}, new=new)
    return role


@transaction.atomic
def delete_role(*, actor, code):
    role = _get_for_change(actor, code)
    if role.is_system:
        raise ValidationError('A built-in role cannot be deleted.')
    if role.users.exists() or role.memberships.exists():
        raise ValidationError('This role is in use. Give its users another role first.')
    record(actor, 'role.deleted', role, label=role.name, old=_values(role))
    role.delete()
