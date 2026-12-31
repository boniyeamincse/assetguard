from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.audit.services import differences, record
from apps.targets.addresses import normalise_target
from apps.targets.models import Exclusion, Target
from apps.targets.signals import approval_ended
from core.permissions import require
from core.utilities.addresses import Kind, network, normalise

# Changing one of these returns the target to "pending". Only adding an exclusion never needs approval.
SCOPE = {'kind', 'value', 'include_subdomains', 'include_resolved_ips', 'allow_injection_tests', 'permission_note'}


def lock_target(actor, target_id, code):
    target = Target.objects.select_for_update().get(pk=target_id)
    require(actor, code, target)
    return target


def ask_again(target, actor):
    """Withdraw any earlier decision. The caller saves the target."""
    target.approval_status = Target.Approval.PENDING
    target.requested_by = actor
    target.approved_by = target.approved_at = target.approval_expires_on = None
    target.decision_note = ''
    approval_ended.send(sender=Target, target=target, actor=actor)


def _save(instance):
    instance.full_clean()
    try:
        with transaction.atomic():
            instance.save()
    except IntegrityError as error:  # someone else saved the same value a moment ago
        raise ValidationError('This was just added by someone else.') from error


@transaction.atomic
def create_target(*, actor, address, **details):
    require(actor, 'targets.add')
    kind, value = normalise_target(address)
    target = Target(kind=kind, value=value, created_by=actor, requested_by=actor, **details)
    _save(target)
    record(actor, 'target.created', target, new={'kind': kind, **details})
    return target


@transaction.atomic
def update_target(*, actor, target_id, address, **details):
    target = lock_target(actor, target_id, 'targets.add')
    kind, value = normalise_target(address)
    old, new = differences(target, {'kind': kind, 'value': value, **details})
    if not new:
        return target
    for field, content in new.items():
        setattr(target, field, content)
    if SCOPE & new.keys():
        old['approval_status'], new['approval_status'] = target.approval_status, Target.Approval.PENDING.value
        ask_again(target, actor)
    _save(target)
    record(actor, 'target.updated', target, old=old, new=new)
    return target


def _exclusion(target, text):
    """The kind and standard form of an exclusion. Refuses one that has no effect, because it is likely a mistake."""
    text = text.strip()
    if text.startswith('/'):
        return Exclusion.Kind.PATH, text
    kind, value = normalise(text)
    if target.kind == Kind.DOMAIN:
        if kind == Kind.DOMAIN and not value.endswith(f'.{target.value}'):
            raise ValidationError(f'{value} is not a subdomain of {target.value}.')
        return kind, value
    if kind == Kind.DOMAIN:
        raise ValidationError('Host names can be excluded only from a domain.')
    scope, excluded = network(target.value), network(value)
    if scope.version != excluded.version or not scope.overlaps(excluded):
        raise ValidationError(f'{value} is not inside {target.value}.')
    if scope.subnet_of(excluded):
        raise ValidationError('This would exclude the whole target.')
    return kind, value


@transaction.atomic
def add_exclusion(*, actor, target_id, address, reason):
    target = lock_target(actor, target_id, 'targets.add')
    kind, value = _exclusion(target, address)
    exclusion = Exclusion(target=target, kind=kind, value=value, reason=reason)
    _save(exclusion)
    target.save(update_fields=['updated_at'])
    record(actor, 'target.exclusion_added', target, new={'excluded': value, 'reason': reason})
    return exclusion


@transaction.atomic
def remove_exclusion(*, actor, target_id, exclusion_id):
    """Removing one widens the scope, so the target needs approval again."""
    target = lock_target(actor, target_id, 'targets.add')
    exclusion = target.exclusions.get(pk=exclusion_id)
    exclusion.delete()
    old = {'excluded': exclusion.value, 'approval_status': target.approval_status}
    ask_again(target, actor)
    target.save()
    record(actor, 'target.exclusion_removed', target, old=old, new={'approval_status': target.approval_status.value})
    return target
