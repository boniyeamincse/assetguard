from collections import Counter
from urllib.parse import urlencode

from django.db.models import Case, Sum, When
from django.urls import reverse

from apps.assets.models.asset import RISK_POINTS
from apps.teams.models import Team


def by_team(items, user, team):
    if not team:
        return items
    teams = Team.objects.allowed(user, 'teams.view').filter(pk=team)
    return items.filter(assigned_team__in=teams)


def list_url(selected, **extra):
    return reverse('vulnerabilities:vulnerability_list') + '?' + urlencode({'filter': 'open', **selected, **extra})


def severity_rows(counts, selected):
    return [
        {'label': key.title(), 'value': counts.get(key, 0), 'key': key, 'url': list_url(selected, severity=key)}
        for key in RISK_POINTS
    ]


def asset_risk(asset, team):
    selected = {'asset': asset.pk}
    if team:
        selected['team'] = team
    counts = Counter(item.severity for item in asset._open())
    rows = severity_rows(counts, selected)
    for row in rows:
        row['weight'] = RISK_POINTS[row['key']]
    return {
        'severity_max': max(counts.values(), default=0),
        'severities': rows,
        'open_url': list_url(selected),
        'accepted_url': list_url(selected, filter='accepted'),
        'accepted': sum(item.status == 'risk_accepted' for item in asset.visible_vulnerabilities),
    }


def risk_sum():
    points = Case(*(When(severity=k, then=v) for k, v in RISK_POINTS.items()), default=0)
    return Sum(points, default=0)
