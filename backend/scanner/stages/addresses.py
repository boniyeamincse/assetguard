"""Which hosts the scan may contact. Later stages use only what these two put into ``work.hosts``."""

import socket

from apps.scans.services import reserve_addresses
from core.utilities.addresses import Kind, network
from scanner.scope import check

from .work import Host, StageFailed


def choose_addresses(work):
    """Every address of an IP target, less the excluded ones."""
    if work.target['kind'] == Kind.DOMAIN:
        return  # the next stage finds and checks the addresses
    whole = network(work.target['value'])
    decisions = ((str(address), check(str(address), work.scan.scope_snapshot)) for address in _hosts(whole))
    work.hosts = [Host(address, (address,)) for address, decision in decisions if decision.allowed]
    if not work.hosts:
        raise StageFailed('Nothing is left to scan: every address is excluded or on the fixed deny list.')


def _hosts(whole):
    # For IPv4 without the network and broadcast addresses.
    return whole.hosts() if whole.num_addresses > 1 else [whole.network_address]


def look_up_names(work):
    if work.target['kind'] != Kind.DOMAIN:
        return
    name = work.target['value']
    decision = check(name, work.scan.scope_snapshot, _resolve)
    if not decision.allowed:
        raise StageFailed(decision.reason)
    reserve_addresses(work.scan, list(decision.addresses))
    work.hosts = [Host(name, decision.addresses)]


def _resolve(name):
    # With a final dot, so that the search domains of this machine are not added.
    answers = socket.getaddrinfo(f'{name}.', None, type=socket.SOCK_STREAM)
    return [answer[4][0] for answer in answers]
