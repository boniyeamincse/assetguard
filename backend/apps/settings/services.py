from django.db import transaction

from apps.audit.services import record
from core.permissions import require

from .models import SystemSetting

# Only non-secret options currently exposed on the settings pages.
OPTIONS = {
    'app_name': ('string', 'Application name'),
    'app_version': ('string', 'Application version'),
    'organization': ('string', 'Organization name'),
    'support_email': ('string', 'Support email'),
    'enable_email_notifications': ('boolean', ''),
    'enable_system_notifications': ('boolean', ''),
    'critical_bug_threshold_days': ('integer', ''),
    'session_timeout_seconds': ('integer', ''),
    'force_https': ('boolean', ''),
    'allow_user_registration': ('boolean', ''),
}


@transaction.atomic
def save_settings(actor, **changes):
    require(actor, 'settings.manage')
    for key, value in sorted(changes.items()):
        kind, description = OPTIONS[key]
        value = str(value)
        setting, created = SystemSetting.objects.select_for_update().get_or_create(
            key=key, defaults={'setting_type': kind, 'description': description, 'value': value}
        )
        if not created and setting.value == value:
            continue
        old = None if created else {'value': setting.value}
        if not created:
            setting.value = value
            setting.save(update_fields=['value', 'updated_at'])
        record(actor, 'setting.updated', setting, label=key, old=old, new={'value': value})
