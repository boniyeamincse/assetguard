from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.assets.models import Asset
from apps.assets.models.asset import RISK_POINTS
from apps.assets.selectors.risk import list_url, risk_sum, severity_rows
from apps.teams.models import Team
from apps.vulnerabilities.constants import OPEN_STATUSES
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.selectors.overview import AGES, PERIODS, PRIORITIES, age_ranges, filters, scope
from apps.vulnerabilities.selectors.vulnerabilities import visible_vulnerabilities
from core.permissions.policy import access_to

from .models import DailySnapshot


def ranked_assets(opened, assets, selected):
    scores = (
        opened.filter(asset__in=assets)
        .values('asset_id', 'asset__asset_name')
        .annotate(score=risk_sum())
        .order_by('-score', 'asset_id')[:10]
    )
    return [
        {
            'label': row['asset__asset_name'],
            'value': row['score'],
            'url': reverse('assets:asset_detail', args=[row['asset_id']]) + '?' + urlencode(selected),
        }
        for row in scores
    ]


def change(user, selected, today, current):
    # Historical totals have no breakdown by owner, assignee or criticality.
    if 'criticality' in selected or not access_to(user, 'vulnerabilities.view').everything:
        return 'No comparison: daily totals are not kept for this selection'
    period = selected['period']
    if period == '12m':
        start = today.replace(year=today.year - 1, day=28 if (today.month, today.day) == (2, 29) else today.day)
    else:
        start = today - timedelta(days=int(period))
    previous = DailySnapshot.objects.filter(date=start, team_id=selected.get('team'), severity__in=PRIORITIES)
    if 'team' in selected:
        previous = previous.filter(team__in=Team.objects.allowed(user, 'teams.view'))
    values = list(previous.values_list('open_count', flat=True))
    if len(values) != len(PRIORITIES):
        return f'No comparison yet: no totals were saved on {date_format(start, "j M Y")}'
    delta = current - sum(values)
    words = f'{abs(delta)} fewer' if delta < 0 else f'{delta} more'
    return (
        f'{words} than on {date_format(start, "j M Y")}' if delta else f'No change since {date_format(start, "j M Y")}'
    )


def overview(user, params):
    now = timezone.now()
    today = timezone.localdate(now)
    selected = filters(params)
    selected.pop('asset', None)
    items = scope(visible_vulnerabilities(user), user, selected)
    assets = Asset.objects.allowed(user, 'assets.view')
    opened = items.filter(status__in=OPEN_STATUSES)
    active = Q(status__in=OPEN_STATUSES)
    counts = items.aggregate(
        **{key: Count('pk', filter=active & Q(severity=key)) for key, _ in Vulnerability.SEVERITY_CHOICES},
        **{key: Count('pk', filter=active & cond) for key, cond in age_ranges(today).items()},
        overdue=Count('pk', filter=active & Q(due_date__lt=now)),
        retest_pending=Count('pk', filter=Q(status='ready_for_retest')),
        total=Count('pk'),
    )
    urgent = sum(counts[key] for key in PRIORITIES)
    stats = [
        {
            'label': 'Open critical and high',
            'value': urgent,
            'url': list_url(selected, severity='urgent'),
            'note': change(user, selected, today, urgent),
        },
        {'label': 'Overdue', 'value': counts['overdue'], 'url': list_url(selected, filter='overdue')},
    ]
    return {
        'as_of': now,
        'selected': selected,
        'periods': PERIODS,
        'criticalities': Asset.CRITICALITY_CHOICES,
        'teams': Team.objects.allowed(user, 'teams.view').order_by('team_name'),
        'severity_max': max(counts[key] for key in RISK_POINTS),
        'age_max': max(counts[key] for key, *_ in AGES),
        'stats': stats,
        'severities': severity_rows(counts, selected),
        'ages': [
            {'label': label, 'value': counts[key], 'url': list_url(selected, age=key)} for key, label, _, _ in AGES
        ],
        'ranking': ranked_assets(opened, assets, selected),
        'oldest': opened.filter(due_date__lt=now).order_by('due_date', 'pk').first() if counts['overdue'] else None,
        'total_assets': assets.count(),
        'total_vulnerabilities': counts['total'],
        'recent_vulnerabilities': items[:10],
        'retest_pending': counts['retest_pending'],
        'critical_open': counts['critical'],
        'high_open': counts['high'],
        'overdue': counts['overdue'],
    }
