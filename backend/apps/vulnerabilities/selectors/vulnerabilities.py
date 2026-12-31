from django.utils import timezone

from apps.vulnerabilities.constants import NEXT_STATUS, OPEN_STATUSES, STATUS_PERMISSION
from apps.vulnerabilities.models import Vulnerability
from core.permissions import can

# Values of the ``filter`` query parameter on the list page.
LIST_FILTERS = {
    'open': {'status__in': OPEN_STATUSES},
    'ready_for_retest': {'status': 'ready_for_retest'},
    'waiting': {'status': 'waiting_for_auto_close'},
    'auto-closed': {'status': 'auto_closed'},
    'closed': {'status': 'closed'},
    'reopened': {'status': 'reopened'},
}


def visible_vulnerabilities(user):
    vulnerabilities = Vulnerability.objects.allowed(user, 'vulnerabilities.view')
    return vulnerabilities.select_related('asset', 'assigned_to', 'resolved_by')


def list_vulnerabilities(filter_type, user):
    """Vulnerabilities for the list page, newest first. Unknown filters show all."""
    queryset = visible_vulnerabilities(user).order_by('-created_at')
    if filter_type == 'assigned-to-me':
        return queryset.filter(assigned_to=user)
    return queryset.filter(**LIST_FILTERS.get(filter_type, {}))


def overdue(user):
    return visible_vulnerabilities(user).filter(due_date__lt=timezone.now(), status__in=OPEN_STATUSES)


def due_for_auto_close(now):
    return Vulnerability.objects.filter(status='waiting_for_auto_close', auto_close_at__lte=now, is_auto_closed=False)


def dashboard_counts(user):
    """Counts shown on the dashboard, keyed by template variable name."""
    visible = visible_vulnerabilities(user)
    open_items = visible.filter(status__in=OPEN_STATUSES)
    counts = {
        f'{severity}_open': open_items.filter(severity=severity).count()
        for severity in ('critical', 'high', 'medium', 'low')
    }
    counts.update(
        total_vulnerabilities=visible.count(),
        overdue=overdue(user).count(),
        retest_pending=visible.filter(status='ready_for_retest').count(),
        closed=visible.filter(status='closed').count(),
        risk_accepted=visible.filter(status='risk_accepted').count(),
    )
    return counts


def available_actions(item, user):
    """Show only actions available from this status for this person."""
    actions = set()
    for target in NEXT_STATUS.get(item.status, ()):
        if target == 'auto_closed':
            continue
        if target == 'waiting_for_auto_close' and item.source != Vulnerability.Source.MANUAL:
            continue
        if can(user, STATUS_PERMISSION[target], item):
            actions.add(target)
    return actions
