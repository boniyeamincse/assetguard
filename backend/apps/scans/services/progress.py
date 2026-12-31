"""What the scanner reports. It has no signed-in user, so these check the state of the scan instead of a permission."""

from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.scans.constants import WITHOUT_RESULT, ScanStatus, StageStatus
from apps.scans.models import Scan, Stage
from apps.scans.overlap import may_share_a_host
from apps.targets.models import Target
from apps.targets.selectors import scope_snapshot

from .requests import cancel
from .states import move

WAIT = timedelta(minutes=1)


class NotYet(Exception):
    """The scan must wait. Try again at ``at``."""

    def __init__(self, at):
        super().__init__(f'Try again at {at}')
        self.at = at


def _opens_at(target, now):
    """When the scan times of the target next begin, or None if scanning is allowed now."""
    start, end, time = target.scan_window_start, target.scan_window_end, now.time()
    if start is None:
        return None
    is_open = start <= time < end if start < end else time >= start or time < end  # may pass midnight
    if is_open:
        return None
    day = now.date() if time < start else now.date() + timedelta(days=1)
    return timezone.make_aware(datetime.combine(day, start))


def _narrowed(scan, target, own):
    """The scope and settings approved for this scan, less whatever was forbidden while it waited (SCN-2)."""
    saved, now = scan.scope_snapshot, scope_snapshot(target)
    scope = {
        'target': saved['target'],
        'approved': [value for value in saved['approved'] if value in now['approved']],
        'exclusions': saved['exclusions'] + [item for item in now['exclusions'] if item not in saved['exclusions']],
        'own': sorted({*saved['own'], *now['own'], *own}),
    }
    speed = min(scan.settings_snapshot['max_requests_per_second'], target.max_requests_per_second)
    return scope, {**scan.settings_snapshot, 'max_requests_per_second': speed}


@transaction.atomic
def begin_scan(scan_id, own=()):
    """Start a waiting scan. ``own`` lists the scanner's own networks.

    Returns None if there is nothing to start, and raises NotYet if the scan must wait. Use the organization's time
    zone (``site_time``) around it.
    """
    # The target first, then the scans: the same order as everywhere else, so that nothing waits in a circle.
    # Without `of` the joined scan would be locked first.
    target = Target.objects.select_for_update(of=('self',)).get(scans=scan_id)
    active = {scan.pk: scan for scan in Scan.objects.active().select_for_update().order_by('pk')}
    scan = active.get(scan_id)
    if scan is None or scan.status != ScanStatus.QUEUED:
        return None
    if not target.is_approved:  # SCN-1
        cancel(scan, None, 'The approval of this target ended before the scan started.')
        return None
    if opens := _opens_at(target, timezone.localtime()):
        raise NotYet(opens)
    running = [other for other in active.values() if other.status == ScanStatus.RUNNING]
    if any(may_share_a_host(scan.scope_snapshot['target'], other.scope_snapshot['target']) for other in running):
        raise NotYet(timezone.now() + WAIT)  # SCN-3
    scan.scope_snapshot, scan.settings_snapshot = _narrowed(scan, target, own)
    move(scan, ScanStatus.RUNNING)
    return scan


def is_cancel_requested(scan_id):
    return Scan.objects.filter(pk=scan_id, cancel_requested_at__isnull=False).exists()


def start_stage(stage):
    changed = Stage.objects.filter(pk=stage.pk, status=StageStatus.PENDING, scan__status=ScanStatus.RUNNING)
    return bool(changed.update(status=StageStatus.RUNNING, started_at=timezone.now()))


def finish_stage(stage, status, error=''):
    """Record how a stage ended. ``error`` is shown to users, so it must not contain secrets."""
    if status not in (StageStatus.COMPLETED, StageStatus.FAILED, StageStatus.SKIPPED):
        raise ValueError(f'{status} is not the end of a stage')
    open_stage = Stage.objects.filter(pk=stage.pk, status__in=(StageStatus.PENDING, StageStatus.RUNNING))
    open_stage.update(status=status, error_summary=error[:300], finished_at=timezone.now())


@transaction.atomic
def finish_scan(scan_id):
    """End a running scan with the status its stages deserve (SCN-4). Does nothing if it has ended."""
    scan = Scan.objects.select_for_update().get(pk=scan_id)
    if scan.status != ScanStatus.RUNNING:
        return scan
    stages = scan.stages.all()
    completed = {stage.name for stage in stages if stage.status == StageStatus.COMPLETED}
    if scan.cancel_requested_at:
        move(scan, ScanStatus.CANCELLED, scan.status_note)
    elif len(completed) == len(stages):
        move(scan, ScanStatus.COMPLETED)
    elif completed - WITHOUT_RESULT:
        move(scan, ScanStatus.PARTIAL, 'Not every stage finished, so something may be missing.')
    else:
        move(scan, ScanStatus.FAILED, 'No stage gave a usable result.')
    return scan
