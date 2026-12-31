"""Serialize status changes and their history on the vulnerability row."""

from datetime import timedelta
from functools import partial

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record
from apps.notifications.services import (
    notify_auto_close_reminder,
    notify_bug_assigned,
    notify_bug_auto_closed,
    notify_bug_reopened,
    notify_bug_resolved,
)
from apps.vulnerabilities.constants import NEXT_STATUS, RETEST_OUTCOMES, STATUS_PERMISSION
from apps.vulnerabilities.models import RetestResult, Vulnerability, VulnerabilityStatusHistory
from apps.vulnerabilities.selectors.assignment import assignable_teams, assignable_users
from apps.vulnerabilities.selectors.vulnerabilities import closing_within_a_day, due_for_auto_close
from apps.vulnerabilities.services.records import assignment, record_assignment
from core.permissions import require

from .deadlines import deadline

AUTO_CLOSE_AFTER = timedelta(days=10)


def _authorize(item, target, actor, result):
    if actor is None:
        if target == 'auto_closed':
            return
        if (
            target == 'reopened'
            and item.status == 'risk_accepted'
            and item.risk_accepted_until
            and item.risk_accepted_until <= timezone.localdate()
        ):
            return
        raise ValidationError('This change needs a user.')
    if target == 'auto_closed':
        raise ValidationError('Only the scheduled job can auto-close a vulnerability.')
    require(actor, 'vulnerabilities.view', item)
    if result or (item.status == 'retesting' and target == 'ready_for_retest'):
        require(actor, 'vulnerabilities.retest', item)
    else:
        require(actor, STATUS_PERMISSION[target], item)


def _validate(item, target, reason, result, until):
    if target in ('reopened', 'rejected', 'risk_accepted') and not reason:
        raise ValidationError('Enter a reason for this change.')
    if result is not None and (item.status != 'retesting' or RETEST_OUTCOMES.get(result) != target):
        raise ValidationError('Start a retest and choose a valid result.')
    if item.source != Vulnerability.Source.MANUAL:
        if target in ('waiting_for_auto_close', 'auto_closed'):
            raise ValidationError('Only manual reports can auto-close.')
        if target == 'verified_fixed' and result != 'passed' and not reason:
            raise ValidationError('Record a passing retest or explain the verification.')
    if target == 'auto_closed' and (not item.auto_close_at or item.auto_close_at > timezone.now()):
        raise ValidationError('The waiting period has not ended.')
    if target == 'risk_accepted':
        today = timezone.localdate()
        try:
            limit = today.replace(year=today.year + 1)
        except ValueError:  # Leap day
            limit = today.replace(year=today.year + 1, day=28)
        if not until or not today < until <= limit:
            raise ValidationError('Choose a future risk end date within one year.')


def _set_assignment(item, actor, user, team):
    previous = assignment(item)
    if not user and not team:
        raise ValidationError('Choose a user or team.')
    if user:
        if not assignable_users(actor).filter(pk=user.pk).exists():
            raise PermissionDenied
        item.assigned_to = user
    if team:
        if not assignable_teams(actor).filter(pk=team.pk).exists():
            raise PermissionDenied
        item.assigned_team = team
    record_assignment(actor, item, previous)
    if item.assigned_to_id and (item.status != 'assigned' or user):
        transaction.on_commit(partial(notify_bug_assigned, item, item.assigned_to, actor))


def _apply_dates(item, target, actor, reason, until):
    now = timezone.now()
    if target == 'fixed':
        item.fixed_at = now
        item.resolved_by = actor
        item.resolved_at = now
        item.resolution_note = reason
    elif target == 'waiting_for_auto_close':
        item.auto_close_at = now + AUTO_CLOSE_AFTER
        transaction.on_commit(partial(notify_bug_resolved, item, actor))
    elif target == 'auto_closed':
        item.auto_closed_at = item.closed_at = now
        item.is_auto_closed = True
        transaction.on_commit(partial(notify_bug_auto_closed, item))
    elif target == 'closed':
        item.closed_at = now
    elif target == 'risk_accepted':
        item.risk_accepted_until = until
    elif target in ('reopened', 'in_progress'):
        item.resolved_by = item.resolved_at = item.fixed_at = item.closed_at = None
        item.auto_close_at = item.auto_closed_at = item.risk_accepted_until = None
        item.is_auto_closed = False
        item.resolution_note = ''
        if target == 'reopened':
            item.due_date = deadline(item.severity, now)
            transaction.on_commit(partial(notify_bug_reopened, item, actor))


@transaction.atomic
def transition(pk, target, actor, *, reason='', until=None, result=None, user=None, team=None):
    item = Vulnerability.objects.select_for_update().get(pk=pk)
    old = item.status
    if target not in NEXT_STATUS.get(old, ()):
        raise ValidationError('That change is unavailable for the current status.')
    _authorize(item, target, actor, result)
    reason = reason.strip()
    _validate(item, target, reason, result, until)
    if target == 'assigned':
        _set_assignment(item, actor, user, team)
    if result:
        retest = RetestResult.objects.create(vulnerability=item, retested_by=actor, result=result, note=reason)
        record(actor, 'vulnerability.retested', retest, label=item.vulnerability_code, new={'result': result})
    previous = {'status': old}
    updated = {'status': target}
    if item.risk_accepted_until or until:
        previous['risk_accepted_until'] = item.risk_accepted_until
    previous_due_date = item.due_date if target == 'reopened' else None
    _apply_dates(item, target, actor, reason, until)
    if 'risk_accepted_until' in previous:
        updated['risk_accepted_until'] = item.risk_accepted_until
    item.status = target
    item.save()
    VulnerabilityStatusHistory.objects.create(
        vulnerability=item,
        previous_due_date=previous_due_date,
        old_status=old,
        new_status=target,
        changed_by=actor,
        note=reason or (f'Retest result: {result}' if result else f'Marked {item.get_status_display()}.'),
    )
    record(actor, 'vulnerability.status_changed', item, label=item.vulnerability_code, old=previous, new=updated)
    return item


@transaction.atomic
def assign(pk, actor, user=None, team=None):
    item = Vulnerability.objects.select_for_update().get(pk=pk)
    require(actor, 'vulnerabilities.view', item)
    require(actor, 'vulnerabilities.assign', item)
    if item.status == 'assigned':
        # Changing only the assignee is not a status transition.
        if (
            (user or team)
            and (not user or user.pk == item.assigned_to_id)
            and (not team or team.pk == item.assigned_team_id)
        ):
            return
        _set_assignment(item, actor, user, team)
        item.save(update_fields=['assigned_to', 'assigned_team', 'updated_at'])
        return
    names = [str(person) for person in (user, team) if person]
    transition(pk, 'assigned', actor, user=user, team=team, reason=f'Assigned to {", ".join(names)}')


@transaction.atomic
def resolve(pk, actor, note='', *, retest=False):
    item = transition(pk, 'fixed', actor, reason=note)
    target = 'ready_for_retest' if retest or item.source == Vulnerability.Source.SCANNER else 'waiting_for_auto_close'
    transition(pk, target, actor)


def record_retest(pk, actor, result, note):
    if result not in RETEST_OUTCOMES:
        raise ValidationError('Choose a valid retest result.')
    transition(pk, RETEST_OUTCOMES[result], actor, reason=note, result=result)


def _process_due(items, target, reason):
    count = 0
    for pk in items.values_list('pk', flat=True).iterator():
        try:
            transition(pk, target, None, reason=reason)
        except (ValidationError, Vulnerability.DoesNotExist):
            # Another worker may have changed the record since the initial query.
            continue
        count += 1
    return count


@transaction.atomic
def remind_auto_close():
    """Remind each assigned user once in a waiting period."""
    items = closing_within_a_day(timezone.now()).select_related('assigned_to').select_for_update(of=('self',))
    return sum(notify_auto_close_reminder(item, since=item.auto_close_at - AUTO_CLOSE_AFTER) for item in items)


def auto_close_due():
    return _process_due(due_for_auto_close(timezone.now()), 'auto_closed', 'Ten-day waiting period ended.')


def reopen_expired_risks():
    due = Vulnerability.objects.filter(status='risk_accepted', risk_accepted_until__lte=timezone.localdate())
    return _process_due(due, 'reopened', 'Risk acceptance expired.')
