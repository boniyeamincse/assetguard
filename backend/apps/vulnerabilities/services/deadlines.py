from datetime import timedelta
from zoneinfo import ZoneInfo

from apps.settings.services import get_settings


def deadline(severity, start):
    if severity == 'informational':
        return None
    site = get_settings()
    days = getattr(site, f'sla_{severity}_days')
    return start.astimezone(ZoneInfo(site.time_zone)) + timedelta(days=days)


def apply_severity_change(before, item):
    item.due_date = before.due_date
    order = list(dict(item.SEVERITY_CHOICES))
    if order.index(item.severity) >= order.index(before.severity):
        return
    reopened = before.status_history.filter(new_status='reopened').first()
    candidate = deadline(item.severity, reopened.created_at if reopened else before.created_at)
    if before.due_date is None or candidate < before.due_date:
        item.due_date = candidate
