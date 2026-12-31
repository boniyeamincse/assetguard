from core.jobs import periodic

from .services import recover_scans


@periodic('* * * * *')
def continue_stopped_scans():
    recover_scans()
