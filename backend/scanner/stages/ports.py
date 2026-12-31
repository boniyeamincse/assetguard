"""Finds machines and their open TCP ports."""

import logging
from collections import defaultdict
from itertools import batched

from django.db import transaction
from django.utils import timezone

from apps.assets.services import ServiceSeen, record_closed_ports, record_observation
from apps.scans.services import is_cancel_requested, record_tool, report_progress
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
BATCH_SECONDS = 60  # how often the scan saves, reports progress and notices that it was cancelled
LONGEST = 3 * 24 * 3600  # seconds


def count_ports(ports):
    """How many ports a list such as "22,80-90" names."""
    ranges = [part.split('-') for part in ports.split(',')]
    return sum(int(part[-1]) - int(part[0]) + 1 for part in ranges)


def find_ports(work):
    scan_addresses(work, list(dict.fromkeys(address for host in work.hosts for address in host.addresses)))


def scan_addresses(work, addresses):
    """Save the open ports of these addresses, which belong to ``work.hosts``, and note them in the work."""
    settings = work.scan.settings_snapshot
    ports, speed = PORTS[settings['ports']], settings['max_requests_per_second']
    seconds_per_address = count_ports(ports) * ATTEMPTS / speed
    _refuse_endless(len(addresses) * seconds_per_address)
    record_tool(work.scan, Naabu.name, VERSIONS[Naabu.name]['version'])

    done = 0
    report_progress(work.stage, done, len(addresses))
    for batch in batched(addresses, max(1, int(BATCH_SECONDS / seconds_per_address))):
        if is_cancel_requested(work.scan.pk):
            raise StageFailed('Stopped because the scan was cancelled.')
        limits = Limits(seconds=60 + 2 * len(batch) * seconds_per_address, requests_per_second=speed)
        _scan(work, ToolRun(Naabu(), StageInput(batch, {'ports': ports}), limits))
        done += len(batch)
        report_progress(work.stage, done, len(addresses))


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
