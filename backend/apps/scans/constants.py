from django.db import models

# The job that the scanner provides. Named here because the apps never import the scanner.
RUN_SCAN = 'scanner.run_scan'


class ScanStatus(models.TextChoices):
    QUEUED = 'queued', 'Waiting'
    RUNNING = 'running', 'Running'
    COMPLETED = 'completed', 'Completed'
    PARTIAL = 'partial', 'Partial'
    FAILED = 'failed', 'Failed'
    CANCELLED = 'cancelled', 'Cancelled'


ACTIVE = (ScanStatus.QUEUED, ScanStatus.RUNNING)

# Every permitted change. See "Scan states" in docs/architecture/platform.md.
NEXT_STATUS = {
    ScanStatus.QUEUED: {ScanStatus.RUNNING, ScanStatus.CANCELLED},
    # Back to the queue when another scan is busy with the same host, the scan times end or the scanner stopped.
    ScanStatus.RUNNING: {
        ScanStatus.QUEUED,
        ScanStatus.COMPLETED,
        ScanStatus.PARTIAL,
        ScanStatus.FAILED,
        ScanStatus.CANCELLED,
    },
}


class StageStatus(models.TextChoices):
    PENDING = 'pending', 'Waiting'
    RUNNING = 'running', 'Running'
    COMPLETED = 'completed', 'Completed'
    FAILED = 'failed', 'Failed'
    SKIPPED = 'skipped', 'Skipped'


class StageName(models.TextChoices):
    SCOPE = 'scope', 'Checking the scope'
    RESOLVE = 'resolve', 'Looking up names'
    PORTS = 'ports', 'Finding hosts and ports'
    SERVICES = 'services', 'Recognising services'
    CRAWL = 'crawl', 'Visiting web pages'
    CHECKS = 'checks', 'Looking for problems'
    SAVE = 'save', 'Saving'


class ProfileKind(models.TextChoices):
    DISCOVERY = 'discovery', 'Discovery'
    QUICK = 'quick', 'Quick'
    FULL = 'full', 'Full'
    WEB = 'web', 'Web'


_FIND_ADDRESSES = (StageName.SCOPE, StageName.RESOLVE)
STAGES = {
    ProfileKind.DISCOVERY: (*_FIND_ADDRESSES, StageName.PORTS, StageName.SERVICES, StageName.SAVE),
    ProfileKind.QUICK: (*_FIND_ADDRESSES, StageName.PORTS, StageName.SERVICES, StageName.CHECKS, StageName.SAVE),
    ProfileKind.FULL: tuple(StageName),
    ProfileKind.WEB: (*_FIND_ADDRESSES, StageName.SERVICES, StageName.CRAWL, StageName.CHECKS, StageName.SAVE),
}

# These find nothing themselves. A scan where only they finished has no usable result.
WITHOUT_RESULT = {StageName.SCOPE, StageName.RESOLVE, StageName.SAVE}
