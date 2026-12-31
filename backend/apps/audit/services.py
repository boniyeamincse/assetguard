"""Writing the audit log."""

from django.db.models import Model

from core.middleware.origin import current_origin

from .actions import ACTIONS
from .models import AuditLog


def _plain(value):
    """A value that stays readable in the log."""
    if value is None or isinstance(value, bool | int | list):
        return value
    return str(getattr(value, 'name', value) if isinstance(value, Model) else value)


def record(actor, action, obj=None, *, label='', old=None, new=None):
    """Write one entry. Call it in the same transaction as the change, so that both happen or neither (AUD-1).

    Never pass passwords, tokens or file contents (AUD-2).
    """
    if action not in ACTIONS:
        raise ValueError(f'Unknown audit action: {action}')
    address, browser = current_origin()
    return AuditLog.objects.create(
        user=actor,
        user_name=actor.username if actor else '',
        action=action,
        record_type=obj._meta.model_name if obj is not None else '',
        record_id=str(obj.pk) if obj is not None else '',
        record_label=(label or str(obj or ''))[:255],
        old_value={name: _plain(value) for name, value in old.items()} if old else None,
        new_value={name: _plain(value) for name, value in new.items()} if new else None,
        ip_address=address,
        user_agent=browser,
    )


def differences(obj, changes):
    """The old and new values of the fields that really change. Call it before changing the object."""
    old = {name: getattr(obj, name) for name, value in changes.items() if getattr(obj, name) != value}
    return old, {name: changes[name] for name in old}
