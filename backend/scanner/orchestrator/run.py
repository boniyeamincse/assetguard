import logging

from apps.scans import services
from apps.scans.constants import StageName, StageStatus
from apps.settings.services import site_time
from scanner.stages import StageFailed, Work, choose_addresses, find_ports, look_up_names, recognise_services, restore
from scanner.tools import ToolFailed, remove_leftovers

from .own_networks import own_networks

logger = logging.getLogger(__name__)


def _save(work):
    """Nothing is left to save yet: the stages before this one save what they find. Findings follow in step 3.2."""


# The function for each stage name. It receives the ``Work``. Phase 3 adds the others; a stage without a
# function is skipped, so the scan cannot look complete.
STAGES = {
    StageName.SCOPE: choose_addresses,
    StageName.RESOLVE: look_up_names,
    StageName.PORTS: find_ports,
    StageName.SERVICES: recognise_services,
    StageName.SAVE: _save,
}


def run_scan(scan_id):
    """Run a waiting scan to its end. Running it twice has no effect. Raises NotYet if it must wait."""
    with site_time():
        scan = services.begin_scan(scan_id, own=own_networks())
    if scan is None:
        return
    remove_leftovers()
    try:
        _run_stages(Work(scan))
    except services.Lost:
        logger.warning('Another scanner continues scan %s', scan.pk)
        return
    except services.NotYet:
        services.pause_scan(scan)
        raise
    services.finish_scan(scan)


def _run_stages(work):
    stages = list(work.scan.stages.all())
    todo = [stage for stage in stages if stage.status == StageStatus.PENDING]
    if len(todo) < len(stages):  # it was stopped before
        try:
            restore(work)
        except StageFailed as error:
            services.finish_stage(todo[0], StageStatus.FAILED, str(error))
            return
    for stage in todo:
        if not _run_stage(work, stage):
            return  # later stages need what this one finds; finish_scan marks them as skipped


def _run_stage(work, stage):
    """Whether the next stage may run."""
    function = STAGES.get(stage.name)
    if function is None:
        services.finish_stage(stage, StageStatus.SKIPPED, 'This version of AssetGuard cannot do this yet.')
        return True
    if not services.start_stage(stage):
        return False
    work.stage, work.next_pulse = stage, 0
    try:
        work.pulse()
        function(work)
    except (services.NotYet, services.Lost):
        raise
    except (StageFailed, ToolFailed) as error:
        services.finish_stage(stage, StageStatus.FAILED, str(error))
        return False
    except Exception:
        # One broken stage must end the scan properly instead of leaving it "running" for ever.
        logger.exception('Stage %s of scan %s failed', stage.name, work.scan.pk)
        services.finish_stage(stage, StageStatus.FAILED, 'Unexpected error. The worker log has the reason.')
        return False
    services.finish_stage(stage, StageStatus.COMPLETED)
    return True
