"""Which hosts the scan may contact. Later stages use only what these two put into ``work.hosts``."""

import secrets
import socket
from pathlib import Path

from apps.scans.services import record_tool, reserve_addresses
from core.utilities.addresses import Kind, network
from scanner.scope import check
from scanner.tools import Limits, StageInput, ToolRun
from scanner.tools.dnsx import Dnsx
from scanner.tools.versions import VERSIONS

from .work import Host, StageFailed

WORDS = Path(__file__).parents[1] / 'data' / 'subdomains.txt'  # common names, collected for this project
RESOLVERS = Path('/etc/resolv.conf')
QUERIES_PER_SECOND = 20  # they go to the DNS server of the organisation, not to the target
WILDCARD_TESTS = 5


def choose_addresses(work):
    """Every address of an IP target, less the excluded ones."""
    if work.target['kind'] == Kind.DOMAIN:
        return  # the next stage finds and checks the addresses
    whole = network(work.target['value'])
    work.hosts = []
    for address in map(str, _hosts(whole)):
        work.pulse()
        if check(address, work.scan.scope_snapshot).allowed:
            work.hosts.append(Host(address, (address,)))
    if not work.hosts:
        raise StageFailed('Nothing is left to scan: every address is excluded or on the fixed deny list.')


def _hosts(whole):
    # For IPv4 without the network and broadcast addresses.
    return whole.hosts() if whole.num_addresses > 1 else [whole.network_address]


def look_up_names(work):
    if work.target['kind'] != Kind.DOMAIN:
        return
    domain = work.target['value']
    decision = check(domain, work.scan.scope_snapshot, resolve)
    hosts = [Host(domain, decision.addresses)] if decision.allowed else []
    if work.target['include_subdomains']:
        hosts += _find_subdomains(work, domain)
    if not hosts:
        raise StageFailed(decision.reason)
    reserve_addresses(work.scan, list(dict.fromkeys(address for host in hosts for address in host.addresses)))
    work.hosts = hosts
    work.save()


def restore(work):
    """Continue from ``Work.save``. The scope may have become narrower since then."""
    saved = work.scan.checkpoint
    if work.target['kind'] == Kind.DOMAIN:
        for name, addresses in saved.get('hosts', ()):
            decision = check(name, work.scan.scope_snapshot, lambda _, addresses=addresses: addresses)
            if decision.allowed:
                work.hosts.append(Host(name, decision.addresses))
    else:
        choose_addresses(work)
    allowed = {address for host in work.hosts for address in host.addresses}
    for address, ports in saved.get('open_ports', {}).items():
        if address in allowed:
            work.open_ports[address].update(ports)
    work.scanned = tuple(saved.get('scanned') or ()) or None
    work.inspected, work.names = set(saved.get('inspected', ())), set(saved.get('names', ()))


def resolve(name):
    """All addresses of a name, for ``check``."""
    # With a final dot, so that the search domains of this machine are not added.
    answers = socket.getaddrinfo(f'{name}.', None, type=socket.SOCK_STREAM)
    return [answer[4][0] for answer in answers]


def _find_subdomains(work, domain):
    """Common names in the domain that exist and may be contacted."""
    record_tool(work.scan, Dnsx.name, VERSIONS[Dnsx.name]['version'])
    # Some domains answer for every name. What a random name gets says nothing about a name from the list.
    random = _query(work, [f'{secrets.token_hex(8)}.{domain}' for _ in range(WILDCARD_TESTS)])
    anything = {address for addresses in random.values() for address in addresses}
    found = _query(work, [f'{word}.{domain}' for word in WORDS.read_text(encoding='utf-8').split()])
    hosts = []
    for name, addresses in sorted(found.items()):
        if anything.issuperset(addresses):
            continue
        decision = check(name, work.scan.scope_snapshot, lambda _, addresses=addresses: addresses)
        if decision.allowed:
            hosts.append(Host(name, decision.addresses))
    return hosts


def _query(work, names):
    limits = Limits(seconds=60 + 4 * len(names) / QUERIES_PER_SECOND, requests_per_second=QUERIES_PER_SECOND)
    run = ToolRun(Dnsx(), StageInput(tuple(names), {'resolvers': _resolvers()}), limits, tick=work.pulse)
    return {seen.name: seen.addresses for seen in run if seen.name in names}


def _resolvers():
    """The DNS servers of this machine. Public ones would learn the names of the target."""
    lines = [line.split() for line in RESOLVERS.read_text(encoding='utf-8').splitlines()]
    servers = [line[1] for line in lines if len(line) > 1 and line[0] == 'nameserver' and '%' not in line[1]]
    if not servers:
        raise StageFailed('This machine has no DNS server in /etc/resolv.conf.')
    return [f'[{server}]:53' if ':' in server else f'{server}:53' for server in servers]
