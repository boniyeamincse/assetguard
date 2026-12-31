from django.utils import timezone

from apps.vulnerabilities.constants import OPEN_STATUSES
from apps.vulnerabilities.models import Vulnerability

# Values of the ``filter`` query parameter on the list page.
LIST_FILTERS = {
    'open': {'status__in': ['new', 'assigned', 'in_progress', 'reopened']},
    'waiting': {'status': 'waiting_for_auto_close'},
    'auto-closed': {'status': 'auto_closed'},
    'closed': {'status': 'closed'},
    'reopened': {'status': 'reopened'},
}


def list_vulnerabilities(filter_type, user):
    """Vulnerabilities for the list page, newest first. Unknown filters show all."""
    queryset = Vulnerability.objects.all().order_by('-created_at')
    if filter_type == 'assigned-to-me':
        return queryset.filter(assigned_to=user)
    return queryset.filter(**LIST_FILTERS.get(filter_type, {}))


def overdue():
    return Vulnerability.objects.filter(due_date__lt=timezone.now(), status__in=OPEN_STATUSES)


def due_for_auto_close(now):
    return Vulnerability.objects.filter(status='waiting_for_auto_close', auto_close_at__lte=now, is_auto_closed=False)


def dashboard_counts():
    """Counts shown on the dashboard, keyed by template variable name."""
    open_items = Vulnerability.objects.filter(status__in=OPEN_STATUSES)
    counts = {
        f'{severity}_open': open_items.filter(severity=severity).count()
        for severity in ('critical', 'high', 'medium', 'low')
    }
    counts.update(
        total_vulnerabilities=Vulnerability.objects.count(),
        overdue=overdue().count(),
        retest_pending=Vulnerability.objects.filter(status='ready_for_retest').count(),
        closed=Vulnerability.objects.filter(status='closed').count(),
        risk_accepted=Vulnerability.objects.filter(status='risk_accepted').count(),
    )
    return counts
