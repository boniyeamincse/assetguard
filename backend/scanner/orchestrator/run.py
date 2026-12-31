import logging

from apps.scans import services
from apps.scans.constants import StageStatus
from apps.settings.services import site_time
from scanner.tools import ToolFailed

from .own_networks import own_networks

logger = logging.getLogger(__name__)

# The function for each stage name. It receives the scan and saves its results as it goes.
# Steps 2.7 and later fill this; a stage without a function is skipped, so the scan cannot look complete.
STAGES = {}


class StageFailed(Exception):
    """A stage could not finish. The text is shown to users."""


def run_scan(scan_id):
    """Run a waiting scan to its end. Running it twice has no effect. Raises NotYet if it must wait."""
    with site_time():
        scan = services.begin_scan(scan_id, own=own_networks())
    if scan is None:
        return
    for stage in scan.stages.all():
        if services.is_cancel_requested(scan.pk) or not _run_stage(scan, stage):
            break  # later stages need what this one finds; finish_scan marks them as skipped
    services.finish_scan(scan.pk)


def _run_stage(scan, stage):
    """Whether the next stage may run."""
    function = STAGES.get(stage.name)
    if function is None:
        services.finish_stage(stage, StageStatus.SKIPPED, 'This version of AssetGuard cannot do this yet.')
        return True
    if not services.start_stage(stage):
        return False
    try:
        function(scan)
    except (StageFailed, ToolFailed) as error:
        services.finish_stage(stage, StageStatus.FAILED, str(error))
        return False
    except Exception:
        # One broken stage must end the scan properly instead of leaving it "running" for ever.
        logger.exception('Stage %s of scan %s failed', stage.name, scan.pk)
        services.finish_stage(stage, StageStatus.FAILED, 'Unexpected error. The worker log has the reason.')
        return False
    services.finish_stage(stage, StageStatus.COMPLETED)
    return True
