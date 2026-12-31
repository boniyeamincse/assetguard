from collections import defaultdict
from dataclasses import dataclass, field

from apps.scans.models import Scan, Stage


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

    @property
    def target(self):
        return self.scan.scope_snapshot['target']
