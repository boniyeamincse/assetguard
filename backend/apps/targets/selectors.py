from .models import Target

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
