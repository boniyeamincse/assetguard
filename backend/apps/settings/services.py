from dataclasses import asdict, dataclass
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record
from core.permissions import require

from .forms import SettingsForm
from .models import SystemSetting


@dataclass(frozen=True)
class SiteSettings:
    app_name: str = settings.PRODUCT_NAME
    app_version: str = '2.0'
    organization: str = ''
    support_email: str = ''
    time_zone: str = settings.TIME_ZONE
    sla_critical_days: int = 2
    sla_high_days: int = 7
    sla_medium_days: int = 15
    sla_low_days: int = 30
    evidence_mb: int = 5
    audit_retention_days: int = 365


def get_settings():
    fields = SettingsForm.base_fields
    values = {}
    for key, value in SystemSetting.objects.filter(key__in=fields).values_list('key', 'value'):
        try:
            values[key] = fields[key].clean(value)
        except ValidationError:
            # A malformed legacy option must not prevent access to the repair form.
            continue
    return SiteSettings(**values)


def site_time():
    """Use the organization's time zone in work that has no signed-in user."""
    return timezone.override(ZoneInfo(get_settings().time_zone))


@transaction.atomic
def save_settings(actor, **changes):
    require(actor, 'settings.manage')
    fields = SettingsForm.base_fields
    if changes.keys() - fields.keys():
        raise ValidationError('Unknown setting.')
    defaults = asdict(SiteSettings())
    for key, raw in sorted(changes.items()):
        value = str(fields[key].clean(raw))
        if value == str(defaults[key]) and not SystemSetting.objects.filter(key=key).exists():
            continue
        kind = 'integer' if isinstance(defaults[key], int) else 'string'
        description = fields[key].label or key.replace('_', ' ').capitalize()
        setting, created = SystemSetting.objects.select_for_update().get_or_create(
            key=key, defaults={'setting_type': kind, 'description': description, 'value': value}
        )
        if not created and setting.value == value:
            continue
        old = None if created else {'value': setting.value}
        if not created:
            setting.value = value
            setting.setting_type = kind
            setting.save(update_fields=['value', 'setting_type', 'updated_at'])
        record(actor, 'setting.updated', setting, label=key, old=old, new={'value': value})
