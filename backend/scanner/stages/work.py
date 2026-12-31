import time
from collections import defaultdict
from dataclasses import dataclass, field

from apps.scans.models import Scan, Stage
from apps.scans.services import beat, save_checkpoint
from apps.settings.services import site_time
from core.utilities.addresses import Kind

PULSE = 3  # seconds


class StageFailed(Exception):
    """A stage could not finish. The text is shown to users."""


@dataclass(frozen=True)
class Host:
    """One asset to be: an IP address, or a hostname with all its addresses. Every address is inside the scope."""

    value: str
    addresses: tuple[str, ...]

    @property
    def is_name(self):
        return self.addresses != (self.value,)


@dataclass
class Work:
    """What the stages of one scan pass on to each other."""

    scan: Scan
    stage: Stage | None = None  # the present one
    hosts: list[Host] = field(default_factory=list)
    open_ports: dict[str, set[int]] = field(default_factory=lambda: defaultdict(set))  # by address
    scanned: tuple[str, int] | None = None  # the last address and port of the port scan
    inspected: set[str] = field(default_factory=set)  # hosts whose services were recognised
    names: set[str] = field(default_factory=set)  # from certificates
    next_pulse: float = 0

    def pulse(self):
        """Call this often, at least every few seconds. Raises an exception if the work must stop."""
        if time.monotonic() < self.next_pulse:
            return
        with site_time():
            if not beat(self.scan):
                raise StageFailed('Stopped because the scan was cancelled.')
        self.next_pulse = time.monotonic() + PULSE

    def save(self):
        """Remember how far the scan came, for ``restore``. What was found is saved as assets already."""
        data = {
            'open_ports': {address: sorted(ports) for address, ports in self.open_ports.items()},
            'scanned': self.scanned,
            'inspected': sorted(self.inspected),
            'names': sorted(self.names),
        }
        if self.target['kind'] == Kind.DOMAIN:  # other hosts follow from the target, and may be many
            data['hosts'] = [[host.value, host.addresses] for host in self.hosts]
        save_checkpoint(self.scan, data)

    @property
    def target(self):
        return self.scan.scope_snapshot['target']
