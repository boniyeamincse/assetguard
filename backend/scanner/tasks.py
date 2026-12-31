"""Jobs of the scanner. Only the worker imports this file (PROCRASTINATE_IMPORT_PATHS)."""

from apps.scans.constants import RUN_SCAN
from apps.scans.services import NotYet
from core.jobs import SCANS, job, start_named

from .orchestrator import run_scan


@job(SCANS, name=RUN_SCAN)
def run(scan_id):
    try:
        run_scan(scan_id)
    except NotYet as wait:
        start_named(SCANS, RUN_SCAN, at=wait.at, scan_id=scan_id)
