from django.utils import timezone

from apps.scans.constants import ACTIVE, NEXT_STATUS, ScanStatus, StageStatus


class InvalidTransition(Exception):
    pass


def move(scan, status, note=''):
    """The only place that changes the status of a scan. The caller has locked it."""
    if status not in NEXT_STATUS.get(scan.status, ()):
        raise InvalidTransition(f'A scan cannot change from {scan.status} to {status}.')
    scan.status, scan.status_note, now = status, note, timezone.now()
    if status == ScanStatus.RUNNING:
        scan.started_at = now
    if status == ScanStatus.QUEUED:
        scan.started_at = None
    if status not in ACTIVE:
        scan.finished_at = now
        left = scan.stages.filter(status__in=(StageStatus.PENDING, StageStatus.RUNNING))
        left.update(status=StageStatus.SKIPPED, finished_at=now)
    scan.save()
