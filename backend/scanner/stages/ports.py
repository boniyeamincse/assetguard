"""Finds machines and their open TCP ports."""

import ipaddress
import logging
from collections import defaultdict
from itertools import batched

from django.db import transaction
from django.utils import timezone

from apps.assets.services import ServiceSeen, record_closed_ports, record_observation
from apps.scans.services import record_tool, report_progress
from scanner.tools import Limits, StageInput, ToolRun
from scanner.tools.naabu import ATTEMPTS, Naabu
from scanner.tools.versions import VERSIONS

from .work import StageFailed

logger = logging.getLogger(__name__)

# Chosen by the project from the services that organisations commonly run: file and mail servers, remote access,
# web servers and panels, directories, databases, queues, monitoring, containers and industrial devices.
COMMON_PORTS = (
    '21-23,25,53,80,81,88,110,111,135,139,143,389,443,445,464,465,500,502,512-515,548,554,587,593,623,631,636,646,'
    '873,902,993,995,1080,1099,1194,1433,1521,1723,1883,2049,2082,2083,2087,2181,2222,2375,2376,2379,3000,3128,3268,'
    '3269,3306,3389,4369,4443,4444,4848,5000,5001,5060,5061,5432,5555,5601,5671,5672,5900,5901,5984,5985,5986,6379,'
    '6443,7001,7002,7443,7474,8000,8001,8006,8008,8009,8080,8081,8088,8089,8090,8161,8200,8443,8500,8834,8883,8888,'
    '9000,9042,9090,9092,9100,9200,9300,9418,9443,10000,10250,10443,11211,15672,16379,20000,27017,47808,50000,50070'
)
PORTS = {'common': COMMON_PORTS, 'all': '1-65535'}
BATCH_SECONDS = 60  # how often the scan saves how far it came
LONGEST = 3 * 24 * 3600  # seconds


def count_ports(ports):
    """How many ports a list such as "22,80-90" names."""
    ranges = [part.split('-') for part in ports.split(',')]
    return sum(int(part[-1]) - int(part[0]) + 1 for part in ranges)


def split_ports(ports, size, after=0):
    """The ports above ``after`` in lists of at most ``size`` ports, each with its last port."""
    ranges = [part.split('-') for part in ports.split(',')]
    numbers = [port for part in ranges for port in range(int(part[0]), int(part[-1]) + 1) if port > after]
    for batch in batched(numbers, size):
        starts = [port for i, port in enumerate(batch) if i == 0 or batch[i - 1] != port - 1]
        ends = [port for i, port in enumerate(batch) if i == len(batch) - 1 or batch[i + 1] != port + 1]
        yield ','.join(f'{start}-{end}' for start, end in zip(starts, ends, strict=True)), batch[-1]


def find_ports(work):
    addresses = list(dict.fromkeys(address for host in work.hosts for address in host.addresses))
    scan_addresses(work, addresses, resumable=True)


def scan_addresses(work, addresses, *, resumable=False):
    """Save the open ports of these addresses, which belong to ``work.hosts``, and note them in the work."""
    settings = work.scan.settings_snapshot
    ports, speed = PORTS[settings['ports']], settings['max_requests_per_second']
    _refuse_endless(len(addresses) * count_ports(ports) * ATTEMPTS / speed)
    record_tool(work.scan, Naabu.name, VERSIONS[Naabu.name]['version'])

    # In a fixed order, so that one address and port say how far the scan came.
    order = sorted(addresses, key=_position)
    report_progress(work.stage, 0, len(order))
    for batch, some_ports, mark in _parts(order, ports, speed, work.scanned if resumable else None):
        work.pulse()
        limits = Limits(
            seconds=60 + 2 * len(batch) * count_ports(some_ports) * ATTEMPTS / speed, requests_per_second=speed
        )
        _scan(work, ToolRun(Naabu(), StageInput(batch, {'ports': some_ports}), limits, tick=work.pulse))
        if resumable:
            work.scanned = mark
            work.save()
        report_progress(work.stage, order.index(batch[-1]) + 1, len(order))


def _position(address):
    address = ipaddress.ip_address(address)
    return address.version, int(address)


def _parts(addresses, ports, speed, scanned):
    """What to scan next, in parts of about a minute: some addresses, or some ports of one address."""
    probes = max(1, BATCH_SECONDS * speed // ATTEMPTS)
    last_address, last_port = scanned or (None, 0)
    if last_address:
        addresses = [item for item in addresses if _position(item) >= _position(last_address)]
    highest = max(int(part.split('-')[-1]) for part in ports.split(','))
    if last_address in addresses and last_port >= highest:
        addresses.remove(last_address)
    if count_ports(ports) <= probes:
        for batch in batched(addresses, probes // count_ports(ports)):
            yield batch, ports, (batch[-1], highest)
        return
    for address in addresses:
        for some_ports, port in split_ports(ports, probes, last_port if address == last_address else 0):
            yield (address,), some_ports, (address, port)


def _refuse_endless(seconds):
    if seconds > LONGEST:
        raise StageFailed(
            f'This could take {seconds / 86400:.0f} days at the speed limit of the target. '
            'Use a smaller target, fewer ports or a higher speed.'
        )


def _scan(work, run):
    found = {address: defaultdict(set) for address in run.inputs.targets}
    try:
        for seen in run:
            if seen.address in found:
                found[seen.address][seen.is_open].add(seen.port)
                if seen.is_open:
                    work.open_ports[seen.address].add(seen.port)
            else:
                logger.warning('%s reported an address that it was not given', run.adapter.name)
    finally:  # keep what was found before a failure
        at = timezone.now()
        for host in work.hosts:
            if any(found.get(address) for address in host.addresses):
                _save(host, found, at)


@transaction.atomic
def _save(host, found, at):
    """Only an open port proves that there is a machine: a firewall may refuse connections for a whole network."""
    results = {address: found[address] for address in host.addresses if address in found}
    services = [
        ServiceSeen(port, address=address) for address, ports in results.items() for port in sorted(ports[True])
    ]
    if services:
        record_observation(
            host=host.value, addresses=host.addresses if host.is_name else None, services=services, at=at
        )
    for address, ports in results.items():
        record_closed_ports(host=host.value, address=address, ports=ports[False], at=at)
