"""Finds scans whose scanner has stopped, for example because the machine was restarted."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.scans.constants import RUN_SCAN, ScanStatus, StageStatus
from apps.scans.models import Scan
from core import jobs

from .progress import finish_scan
from .states import back_to_queue

SILENCE = timedelta(minutes=2)  # a working scanner reports every few seconds
MOST = 3  # a scan that stops the scanner each time must not go on for ever


def recover_scans():
    """Continue these scans. Returns how many."""
    before = timezone.now() - SILENCE
    stopped = Scan.objects.filter(status=ScanStatus.RUNNING, heartbeat_at__lt=before)
    waiting = Scan.objects.filter(status=ScanStatus.QUEUED, queued_at__lt=before)
    found = [*stopped.values_list('pk', flat=True), *waiting.values_list('pk', flat=True)]
    return sum(_recover(pk, before) for pk in found)


@transaction.atomic
def _recover(pk, before):
    scan = Scan.objects.select_for_update().get(pk=pk)
    if scan.status == ScanStatus.QUEUED:
        if jobs.is_waiting(RUN_SCAN, scan_id=pk):
            return False
    elif scan.status != ScanStatus.RUNNING or scan.heartbeat_at >= before:
        return False  # it reported or ended in the meantime
    elif scan.cancel_requested_at:
        finish_scan(scan)
        return False
    elif scan.recoveries >= MOST:
        scan.stages.filter(status=StageStatus.RUNNING).update(
            status=StageStatus.FAILED,
            finished_at=timezone.now(),
            error_summary='The scanner stopped several times during this stage. The worker log may have the reason.',
        )
        finish_scan(scan)
        return False
    else:
        scan.recoveries += 1
        back_to_queue(scan)
    jobs.start_named(jobs.SCANS, RUN_SCAN, scan_id=pk)
    return True
