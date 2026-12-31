from django.db.models import Q

from .models import AuditLog


def search_log(search='', action='', start=None, end=None, user='', record=''):
    """Entries for the audit page, newest first. Empty filters are ignored."""
    entries = AuditLog.objects.all()
    if search:
        entries = entries.filter(Q(user_name__icontains=search) | Q(record_label__icontains=search))
    if user:
        entries = entries.filter(user_name__iexact=user)
    if record:
        entries = entries.filter(
            Q(record_label__icontains=record) | Q(record_id=record) | Q(record_type__iexact=record)
        )
    if action:
        entries = entries.filter(action=action)
    if start:
        entries = entries.filter(created_at__date__gte=start)
    if end:
        entries = entries.filter(created_at__date__lte=end)
    return entries


def count_recent(action, since, **filters):
    """How often an action happened after a time, for limits. Filters are fields of AuditLog."""
    return AuditLog.objects.filter(action=action, created_at__gte=since, **filters).count()
