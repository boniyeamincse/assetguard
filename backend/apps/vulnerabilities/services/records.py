from django.db import transaction

from apps.audit.services import differences, record
from apps.notifications.services import notify_critical_bug_created
from apps.vulnerabilities.models import Vulnerability, VulnerabilityComment
from core.permissions import require

from .deadlines import apply_severity_change

ASSIGNMENT = ('assigned_to_id', 'assigned_team_id')
DETAILS = ('asset_id', 'priority', 'due_date', 'bug_type', 'cvss_score')


def assignment(item):
    return {name: getattr(item, name) for name in ASSIGNMENT}


def record_assignment(actor, item, old):
    new = assignment(item)
    if old != new:
        record(actor, 'vulnerability.assigned', item, label=item.vulnerability_code, old=old, new=new)


@transaction.atomic
def save_vulnerability(actor, form):
    item = form.save(commit=False)
    if not item.pk:
        require(actor, 'vulnerabilities.report', item.asset)
        item.reported_by = actor
        item.save()
        values = {name: getattr(item, name) for name in (*DETAILS, 'severity', *ASSIGNMENT)}
        record(actor, 'vulnerability.created', item, label=item.vulnerability_code, new=values)
        if item.assigned_to_id or item.assigned_team_id:
            record_assignment(actor, item, dict.fromkeys(ASSIGNMENT))
        if item.severity == 'critical':
            notify_critical_bug_created(item, actor)
        return item

    before = Vulnerability.objects.select_for_update().get(pk=item.pk)
    require(actor, 'vulnerabilities.triage', before)
    item.due_date = before.due_date
    if before.severity != item.severity:
        require(actor, 'vulnerabilities.change_severity', before)
        apply_severity_change(before, item)
        record(
            actor,
            'vulnerability.severity_changed',
            item,
            label=item.vulnerability_code,
            old={'severity': before.severity},
            new={'severity': item.severity},
        )
    if assignment(before) != assignment(item):
        require(actor, 'vulnerabilities.assign', before)
        record_assignment(actor, item, assignment(before))
    old, new = differences(before, {name: getattr(item, name) for name in DETAILS})
    fields = [key for key in form.changed_data if key not in ('severity', 'assigned_to', 'assigned_team')]
    if fields or new:
        record(
            actor, 'vulnerability.updated', item, label=item.vulnerability_code, old=old, new=new or {'fields': fields}
        )
    item.save(update_fields=list(form.fields) + ['due_date', 'updated_at'])
    return item


@transaction.atomic
def add_comment(actor, item, text):
    require(actor, 'vulnerabilities.comment', item)
    comment = VulnerabilityComment.objects.create(vulnerability=item, user=actor, comment=text)
    record(actor, 'vulnerability.commented', comment, label=item.vulnerability_code)
