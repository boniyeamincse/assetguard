from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.teams.models import Team
from apps.vulnerabilities.constants import OPEN_STATUSES
from apps.vulnerabilities.models import Vulnerability

from .models import DailySnapshot


def totals(today, now, *fields):
    def count(condition):
        return Count('pk', filter=condition, distinct=True)

    opened = Q(status__in=OPEN_STATUSES)
    changed = Q(status_history__created_at__date=today)
    return (
        Vulnerability.objects.order_by()
        .values('severity', *fields)
        .annotate(
            open_count=count(opened),
            overdue_count=count(opened & Q(due_date__lt=now)),
            new_count=count(Q(created_at__date=today)),
            verified_count=count(changed & Q(status_history__new_status='verified_fixed')),
            accepted_count=count(changed & Q(status_history__new_status='risk_accepted')),
        )
    )


@transaction.atomic
def take_daily_snapshot():
    now = timezone.now()
    today = timezone.localdate(now)
    if DailySnapshot.objects.filter(date=today).exists():
        return
    counts = {(None, row['severity']): row for row in totals(today, now)}
    for row in totals(today, now, 'assigned_team_id'):
        team = row.pop('assigned_team_id')
        if team is not None:
            counts[team, row['severity']] = row
    teams = [None, *Team.objects.values_list('pk', flat=True)]
    rows = [
        DailySnapshot(date=today, team_id=team, **counts.get((team, key), {'severity': key}))
        for team in teams
        for key, _ in Vulnerability.SEVERITY_CHOICES
    ]
    DailySnapshot.objects.bulk_create(rows, ignore_conflicts=True)
