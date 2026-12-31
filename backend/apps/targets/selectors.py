from urllib.parse import urlsplit

from django.conf import settings

from core.utilities.addresses import Kind, network

from .models import Exclusion, Target

STATUS_FILTERS = [*Target.Approval.choices, ('expired', 'Approval expired')]


def visible_targets(user):
    return Target.objects.allowed(user, 'targets.view').select_related('created_by', 'requested_by', 'approved_by')


def search_targets(user, search='', status=''):
    """For the list page. Unknown filters are ignored."""
    targets = visible_targets(user)
    if search:
        targets = targets.filter(value__icontains=search)
    if status == 'expired':
        targets = targets.expired()
    elif status == Target.Approval.APPROVED:
        targets = targets.approved()
    elif status in Target.Approval.values:
        targets = targets.filter(approval_status=status)
    return targets


def _describe(target):
    fields = ('kind', 'value', 'include_subdomains', 'include_resolved_ips')
    return {name: getattr(target, name) for name in fields}


def scope_snapshot(target):
    """Plain data for ``scanner.scope.check``, to save with a scan so that later changes do not affect it.

    Exclusions of all targets are included, whatever their approval: "never contact" is about the address (SCN-2).
    """
    approved = Target.objects.approved().exclude(kind=Kind.DOMAIN).exclude(pk=target.pk)
    exclusions = Exclusion.objects.select_related('target').order_by('pk')
    site = urlsplit(settings.SITE_URL).hostname
    return {
        'target': _describe(target),
        'approved': list(approved.order_by('pk').values_list('value', flat=True)),
        'exclusions': [
            {'kind': item.kind, 'value': item.value, 'target': _describe(item.target)} for item in exclusions
        ],
        'own': [str(network(value)) for value in settings.OWN_NETWORKS] + ([site] if site else []),
    }
