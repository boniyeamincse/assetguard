from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import record
from apps.scans.constants import RUN_SCAN, STAGES, ScanStatus
from apps.scans.models import Profile, Scan, Stage
from apps.targets.models import Target
from apps.targets.selectors import scope_snapshot
from core import jobs
from core.permissions import require

from .states import move


def _settings(profile, target):
    return {
        'profile': profile.name,
        'kind': profile.kind,
        'ports': 'common',
        **profile.settings,
        'max_requests_per_second': target.max_requests_per_second,
        'allow_injection_tests': target.allow_injection_tests,  # SCN-5
    }


@transaction.atomic
def request_scan(*, actor, target_id, profile_id):
    """Queue a scan of an approved target (SCN-1). It starts when the scanner is free and the scan times allow it."""
    require(actor, 'scans.run')
    target = Target.objects.allowed(actor, 'targets.view').select_for_update().get(pk=target_id)
    profile = Profile.objects.get(pk=profile_id)
    if not target.is_approved:
        raise ValidationError(f'This target cannot be scanned. Its status is "{target.status_label}".')
    try:
        with transaction.atomic():
            scan = Scan.objects.create(
                target=target,
                profile=profile,
                requested_by=actor,
                scope_snapshot=scope_snapshot(target),
                settings_snapshot=_settings(profile, target),
            )
    except IntegrityError as error:
        raise ValidationError('This scan is already waiting or running.') from error
    Stage.objects.bulk_create(
        Stage(scan=scan, name=name, position=position) for position, name in enumerate(STAGES[profile.kind])
    )
    record(actor, 'scan.requested', scan, new={'target': target.value, 'profile': profile.name})
    jobs.start_named(jobs.SCANS, RUN_SCAN, scan_id=scan.pk)
    return scan


def cancel(scan, actor, note):
    """Stop a locked scan: at once if it is waiting, otherwise the scanner stops it. Asking again changes nothing."""
    if scan.cancel_requested_at:
        return
    scan.cancel_requested_at = timezone.now()
    if scan.status == ScanStatus.QUEUED:
        move(scan, ScanStatus.CANCELLED, note)
    else:
        scan.status_note = note
        scan.save(update_fields=['cancel_requested_at', 'status_note'])
    record(actor, 'scan.cancelled', scan, new={'reason': note})


@transaction.atomic
def request_cancel(*, actor, scan_id):
    require(actor, 'scans.run')
    scan = Scan.objects.allowed(actor, 'scans.view').select_for_update().get(pk=scan_id)
    if scan.status not in (ScanStatus.QUEUED, ScanStatus.RUNNING):
        raise ValidationError('This scan has already ended.')
    cancel(scan, actor, 'Cancelled by a user.')
    return scan


def cancel_scans_of(*, target, actor, **signal):
    """Called in the transaction in which the target stops being approved."""
    for scan in Scan.objects.active().filter(target=target).select_for_update().order_by('pk'):
        cancel(scan, actor, 'Scanning this target is no longer approved.')
