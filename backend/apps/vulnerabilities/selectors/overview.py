"""Shared predicates for the overview and the lists behind it."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.assets.models import Asset
from apps.assets.selectors.risk import by_team
from apps.vulnerabilities.constants import OPEN_STATUSES
from apps.vulnerabilities.models import Vulnerability

PRIORITIES = ('critical', 'high')
PERIODS = {'30': '30 days', '90': '90 days', '12m': '12 months'}
AGES = (
    ('week', '0–7 days', 0, 7),
    ('month', '8–30 days', 8, 30),
    ('quarter', '31–90 days', 31, 90),
    ('older', 'Over 90 days', 91, None),
)


def filters(params):
    selected = {'period': params.get('period') if params.get('period') in PERIODS else '30'}
    if params.get('criticality') in dict(Asset.CRITICALITY_CHOICES):
        selected['criticality'] = params['criticality']
    for key in ('asset', 'team'):
        value = params.get(key, '')
        if value.isascii() and value.isdecimal() and len(value) <= 18:
            selected[key] = value
    return selected


def scope(items, user, selected):
    items = by_team(items, user, selected.get('team'))
    if 'criticality' in selected:
        items = items.filter(asset__criticality=selected['criticality'])
    if 'asset' in selected:
        items = items.filter(asset_id=selected['asset'])
    return items


def age_ranges(today):
    ranges = {}
    for key, _, low, high in AGES:
        condition = Q(created_at__date__lte=today - timedelta(days=low))
        if high is not None:
            condition &= Q(created_at__date__gte=today - timedelta(days=high))
        ranges[key] = condition
    return ranges


def drill_down(items, user, params):
    items = scope(items, user, filters(params))
    severity = params.get('severity')
    if severity == 'urgent':
        items = items.filter(severity__in=PRIORITIES)
    elif severity in dict(Vulnerability.SEVERITY_CHOICES):
        items = items.filter(severity=severity)
    if params.get('filter') == 'overdue':
        items = items.filter(status__in=OPEN_STATUSES, due_date__lt=timezone.now())
    if params.get('filter') == 'accepted':
        items = items.filter(status='risk_accepted')
    if params.get('age'):
        items = items.filter(age_ranges(timezone.localdate()).get(params['age'], Q()))
    return items
