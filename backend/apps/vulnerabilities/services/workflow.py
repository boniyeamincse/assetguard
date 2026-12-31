"""Status changes in the vulnerability lifecycle.

Each function checks the user's permission for the record.

Every change made by a user is saved together with a status history entry that
records the status the vulnerability really had before the change.
"""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.notifications.services import (
    notify_bug_assigned,
    notify_bug_auto_closed,
    notify_bug_reopened,
    notify_bug_resolved,
)
from apps.vulnerabilities.models import RetestResult, VulnerabilityStatusHistory
from apps.vulnerabilities.selectors.vulnerabilities import due_for_auto_close
from core.permissions import require

AUTO_CLOSE_AFTER = timedelta(days=10)


def _change_status(vulnerability, new_status, changed_by, note=''):
    old_status = vulnerability.status
    vulnerability.status = new_status
    with transaction.atomic():
        vulnerability.save()
        VulnerabilityStatusHistory.objects.create(
            vulnerability=vulnerability,
            old_status=old_status,
            new_status=new_status,
            changed_by=changed_by,
            note=note,
        )


def assign(vulnerability, changed_by, user=None, team=None):
    require(changed_by, 'vulnerabilities.assign', vulnerability)
    note_parts = []
    if user:
        vulnerability.assigned_to = user
        note_parts.append(f'User: {user.get_full_name()}')
    if team:
        vulnerability.assigned_team = team
        note_parts.append(f'Team: {team.team_name}')
    if not note_parts:
        return
    _change_status(vulnerability, 'assigned', changed_by, f'Assigned to {", ".join(note_parts)}')
    if vulnerability.assigned_to:
        notify_bug_assigned(vulnerability, vulnerability.assigned_to, changed_by)


def update_status(vulnerability, new_status, changed_by):
    code = 'vulnerabilities.accept_risk' if new_status == 'risk_accepted' else 'vulnerabilities.triage'
    require(changed_by, code, vulnerability)
    if new_status == 'fixed':
        vulnerability.fixed_at = timezone.now()
    elif new_status == 'closed':
        vulnerability.closed_at = timezone.now()
    _change_status(vulnerability, new_status, changed_by)


def record_retest(vulnerability, result, note, retested_by):
    require(retested_by, 'vulnerabilities.retest', vulnerability)
    new_status = vulnerability.status
    if result == 'passed':
        new_status = 'verified_fixed'
        vulnerability.closed_at = timezone.now()
    elif result == 'failed':
        new_status = 'reopened'
    with transaction.atomic():
        RetestResult.objects.create(vulnerability=vulnerability, retested_by=retested_by, result=result, note=note)
        _change_status(vulnerability, new_status, retested_by, f'Retest result: {result}')


def close(vulnerability, changed_by):
    require(changed_by, 'vulnerabilities.triage', vulnerability)
    vulnerability.closed_at = timezone.now()
    _change_status(vulnerability, 'closed', changed_by)


def reopen(vulnerability, changed_by):
    require(changed_by, 'vulnerabilities.reopen', vulnerability)
    _change_status(vulnerability, 'reopened', changed_by)


def start_progress(vulnerability, changed_by):
    require(changed_by, 'vulnerabilities.work', vulnerability)
    _change_status(vulnerability, 'in_progress', changed_by, f'Marked in progress by {changed_by.get_full_name()}')


def resolve(vulnerability, resolved_by, resolution_note=''):
    """Mark as resolved; it closes automatically unless reopened in time."""
    require(resolved_by, 'vulnerabilities.work', vulnerability)
    now = timezone.now()
    vulnerability.resolved_by = resolved_by
    vulnerability.resolved_at = now
    vulnerability.auto_close_at = now + AUTO_CLOSE_AFTER
    vulnerability.resolution_note = resolution_note
    _change_status(vulnerability, 'waiting_for_auto_close', resolved_by, f'Resolved by {resolved_by.get_full_name()}')
    notify_bug_resolved(vulnerability, resolved_by)


def reopen_resolved(vulnerability, changed_by):
    """Reopen and clear everything recorded when it was resolved."""
    require(changed_by, 'vulnerabilities.reopen', vulnerability)
    vulnerability.resolved_by = None
    vulnerability.resolved_at = None
    vulnerability.auto_close_at = None
    vulnerability.auto_closed_at = None
    vulnerability.is_auto_closed = False
    vulnerability.resolution_note = ''
    _change_status(vulnerability, 'reopened', changed_by, f'Reopened by {changed_by.get_full_name()}')
    notify_bug_reopened(vulnerability, changed_by)


def auto_close_due():
    """Close every resolved vulnerability whose waiting period is over."""
    now = timezone.now()
    count = 0
    for vulnerability in due_for_auto_close(now):
        vulnerability.status = 'auto_closed'
        vulnerability.is_auto_closed = True
        vulnerability.auto_closed_at = now
        vulnerability.save()
        notify_bug_auto_closed(vulnerability)
        count += 1
    return count
