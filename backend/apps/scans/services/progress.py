"""What the scanner reports. It has no signed-in user, so these check the state of the scan instead of a permission."""

from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.scans.constants import WITHOUT_RESULT, ScanStatus, StageStatus
from apps.scans.models import Scan, Stage
from apps.scans.overlap import scans_share_a_host
from apps.targets.models import Target
from apps.targets.selectors import scope_snapshot

from .requests import cancel
from .states import back_to_queue, move

WAIT = timedelta(minutes=1)


class Lost(Exception):
    """Another scanner has this scan now, or it has ended. Stop without changing anything."""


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
    if any(scans_share_a_host(scan, other) for other in running):
        raise NotYet(timezone.now() + WAIT)  # SCN-3
    scan.scope_snapshot, scan.settings_snapshot = _narrowed(scan, target, own)
    move(scan, ScanStatus.RUNNING)
    return scan


def reserve_addresses(scan, addresses):
    """Record what the names in the target point to, before contacting it.

    Raises NotYet, with the scan waiting again, if another scan is busy with one of these addresses (SCN-3).
    """
    if not _reserve(scan.pk, addresses, or_wait=True):
        raise NotYet(timezone.now() + WAIT)
    scan.resolved_addresses = addresses


def reserve_more_addresses(scan, addresses):
    """The same for addresses found later. Returns False, and the scan goes on without them, if they are busy."""
    addresses = [*scan.resolved_addresses, *(item for item in addresses if item not in scan.resolved_addresses)]
    if reserved := _reserve(scan.pk, addresses, or_wait=False):
        scan.resolved_addresses = addresses
    return reserved


@transaction.atomic
def _reserve(scan_id, addresses, *, or_wait):
    active = {scan.pk: scan for scan in Scan.objects.active().select_for_update().order_by('pk')}
    scan = active.pop(scan_id)
    scan.resolved_addresses = addresses
    running = [other for other in active.values() if other.status == ScanStatus.RUNNING]
    if scan.cancel_requested_at or not any(scans_share_a_host(scan, other) for other in running):
        scan.save(update_fields=['resolved_addresses'])
        return True
    if not or_wait:
        return False
    scan.resolved_addresses, scan.started_at = [], None
    scan.stages.update(status=StageStatus.PENDING, done=0, total=0, started_at=None, finished_at=None, error_summary='')
    move(scan, ScanStatus.QUEUED)
    return False


def record_tool(scan, name, version):
    """Which version of a tool the results come from."""
    scan.tool_versions = {**scan.tool_versions, name: version}
    Scan.objects.filter(pk=scan.pk).update(tool_versions=scan.tool_versions)


def report_progress(stage, done, total):
    Stage.objects.filter(pk=stage.pk).update(done=done, total=total)


def beat(scan):
    """Say that the scanner still works on this scan, every few seconds. Returns False if it was cancelled.

    Raises Lost, or NotYet when the scan times of the target end. Use ``site_time`` around it.
    """
    mine = Scan.objects.filter(pk=scan.pk, status=ScanStatus.RUNNING, run_number=scan.run_number)
    if not mine.update(heartbeat_at=timezone.now()):
        raise Lost
    now = Scan.objects.select_related('target').get(pk=scan.pk)
    if now.cancel_requested_at:
        return False
    if opens := _opens_at(now.target, timezone.localtime()):
        raise NotYet(opens)
    return True


@transaction.atomic
def pause_scan(scan):
    """Put a scan that must wait back in the queue. It continues where it stopped."""
    found = Scan.objects.select_for_update().get(pk=scan.pk)
    if found.status == ScanStatus.RUNNING and found.run_number == scan.run_number:
        back_to_queue(found)


def save_checkpoint(scan, data):
    Scan.objects.filter(pk=scan.pk, run_number=scan.run_number).update(checkpoint=data)


def start_stage(stage):
    mine = Stage.objects.filter(pk=stage.pk, scan__status=ScanStatus.RUNNING, scan__run_number=stage.scan.run_number)
    return bool(mine.filter(status=StageStatus.PENDING).update(status=StageStatus.RUNNING, started_at=timezone.now()))


def finish_stage(stage, status, error=''):
    """Record how a stage ended. ``error`` is shown to users, so it must not contain secrets."""
    if status not in (StageStatus.COMPLETED, StageStatus.FAILED, StageStatus.SKIPPED):
        raise ValueError(f'{status} is not the end of a stage')
    mine = Stage.objects.filter(pk=stage.pk, scan__run_number=stage.scan.run_number)
    open_stage = mine.filter(status__in=(StageStatus.PENDING, StageStatus.RUNNING))
    open_stage.update(status=status, error_summary=error[:300], finished_at=timezone.now())


@transaction.atomic
def finish_scan(scan):
    """End a running scan with the status its stages deserve (SCN-4).

    Does nothing if it has ended, or if another scanner continues it.
    """
    run_number, scan = scan.run_number, Scan.objects.select_for_update().get(pk=scan.pk)
    if scan.status != ScanStatus.RUNNING or scan.run_number != run_number:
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
