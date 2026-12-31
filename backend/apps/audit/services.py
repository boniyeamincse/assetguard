"""Writing the audit log."""

from django.db.models import Model

from core.middleware.origin import current_origin, request_origin

from .actions import ACTIONS
from .models import AuditLog


def _plain(value):
    """A value that stays readable in the log."""
    if value is None or isinstance(value, bool | int | list):
        return value
    return str(getattr(value, 'name', value) if isinstance(value, Model) else value)


def _values(fields):
    # Never serialize arbitrary nested objects or request data.
    sensitive = (
        'password',
        'token',
        'secret',
        'cookie',
        'authorization',
        'file',
        'content',
        'evidence',
        'api_key',
        'credential',
    )
    values = {}
    for name, value in (fields or {}).items():
        if any(word in name.lower() for word in sensitive) or isinstance(value, (dict, bytes, bytearray, memoryview)):
            continue
        if isinstance(value, list) and not all(isinstance(v, (str, int)) for v in value):
            continue
        values[name] = _plain(value)
    return values or None


def record(actor, action, obj=None, old=None, new=None, request=None, *, label=''):
    """Write one entry. Call it in the same transaction as the change, so that both happen or neither (AUD-1).

    Never pass passwords, tokens or file contents (AUD-2).
    """
    if action not in ACTIONS:
        raise ValueError(f'Unknown audit action: {action}')
    address, browser = request_origin(request) if request is not None else current_origin()
    return AuditLog.objects.create(
        user=actor,
        user_name=actor.username if actor else '',
        action=action,
        record_type=obj._meta.model_name if obj is not None else '',
        record_id=str(obj.pk) if obj is not None else '',
        record_label=(label or str(obj or ''))[:255],
        old_value=_values(old),
        new_value=_values(new),
        ip_address=address,
        user_agent=browser,
    )


def differences(obj, changes):
    """The old and new values of the fields that really change. Call it before changing the object."""
    old = {name: getattr(obj, name) for name, value in changes.items() if getattr(obj, name) != value}
    return old, {name: changes[name] for name in old}
