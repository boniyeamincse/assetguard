from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record
from apps.targets.models import Target
from apps.targets.signals import approval_ended

from .targets import ask_again, lock_target

Approval = Target.Approval


def _require_status(target, status):
    if target.approval_status != status:
        raise ValidationError(f'This target is now "{target.status_label}". Look at it again before deciding.')


def _reason(text, message):
    text = text.strip()
    if not text:
        raise ValidationError(message)
    return text


def _decide(target, actor, status, action, note, **details):
    old = target.approval_status
    target.approval_status = status
    target.decision_note = note
    for field, value in details.items():
        setattr(target, field, value)
    target.save()
    new = {'approval_status': status.value, 'note': note}
    if status == Approval.APPROVED:
        new['valid_until'] = target.approval_expires_on
    record(actor, action, target, old={'approval_status': old}, new=new)
    return target


@transaction.atomic
def approve_target(*, actor, target_id, seen, expires_on=None, note=''):
    """Permit scanning. ``seen`` is the ``version`` of the target the person read before deciding."""
    target = lock_target(actor, target_id, 'targets.approve')
    _require_status(target, Approval.PENDING)
    if target.version != seen:
        raise ValidationError('This target changed after you opened it. Read it again before approving.')
    if target.is_own(actor):  # ACC-5a
        if not actor.is_super_admin():
            raise PermissionDenied
        note = _reason(note, 'You asked for this approval yourself. Confirm in writing that scanning is permitted.')
    if expires_on and expires_on < timezone.localdate():
        raise ValidationError('Choose today or a later day as the last day.')
    return _decide(
        target,
        actor,
        Approval.APPROVED,
        'target.approved',
        note.strip(),
        approved_by=actor,
        approved_at=timezone.now(),
        approval_expires_on=expires_on,
    )


@transaction.atomic
def reject_target(*, actor, target_id, note):
    target = lock_target(actor, target_id, 'targets.approve')
    _require_status(target, Approval.PENDING)
    return _decide(target, actor, Approval.REJECTED, 'target.rejected', _reason(note, 'Say why you reject it.'))


@transaction.atomic
def revoke_target(*, actor, target_id, note):
    target = lock_target(actor, target_id, 'targets.approve')
    _require_status(target, Approval.APPROVED)
    approval_ended.send(sender=Target, target=target, actor=actor)
    return _decide(target, actor, Approval.REVOKED, 'target.revoked', _reason(note, 'Say why you withdraw it.'))


@transaction.atomic
def request_approval(*, actor, target_id):
    """Ask again after a rejection, a withdrawal or the end of an approval."""
    target = lock_target(actor, target_id, 'targets.add')
    if target.approval_status == Approval.PENDING or target.is_approved:
        raise ValidationError('This target does not need a new request.')
    old = target.approval_status
    ask_again(target, actor)
    target.save()
    record(
        actor,
        'target.approval_requested',
        target,
        old={'approval_status': old},
        new={'approval_status': target.approval_status.value},
    )
    return target
