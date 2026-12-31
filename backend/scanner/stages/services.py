"""Recognises what answers on the open ports: websites, their software and their certificates."""

from itertools import batched

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.assets.services import ServiceSeen, record_observation
from apps.scans.services import is_cancel_requested, record_tool, report_progress, reserve_more_addresses
from core.utilities.addresses import Kind, normalise
from scanner.scope import check
from scanner.tools import Limits, StageInput, ToolRun
from scanner.tools.endpoints import endpoint
from scanner.tools.httpx import Httpx
from scanner.tools.tlsx import Tlsx
from scanner.tools.versions import VERSIONS

from .addresses import resolve
from .ports import scan_addresses
from .work import Host, StageFailed

HOSTS_AT_ONCE = 20  # only IP addresses: a website needs its own run, which asks for its name
SECONDS_PER_ENDPOINT = 15  # at most: a TLS, an HTTPS and an HTTP attempt


def recognise_services(work):
    for adapter in (Tlsx, Httpx):
        record_tool(work.scan, adapter.name, VERSIONS[adapter.name]['version'])
    names = _inspect(work, work.hosts, done=0)
    # Once, not again for the certificates of these: the list of names could go on for ever.
    known = len(work.hosts)
    _add_hosts(work, names - {host.value for host in work.hosts})
    _inspect(work, work.hosts[known:], done=known)


def _inspect(work, hosts, done):
    """Save what is found and return the names in the certificates."""
    names = set()
    report_progress(work.stage, done, done + len(hosts))
    addresses = [host for host in hosts if not host.is_name]
    groups = [*batched(addresses, HOSTS_AT_ONCE), *((host,) for host in hosts if host.is_name)]
    for group in groups:
        if is_cancel_requested(work.scan.pk):
            raise StageFailed('Stopped because the scan was cancelled.')
        names |= _inspect_group(work, group)
        done += len(group)
        report_progress(work.stage, done, len(work.hosts))
    return names


def _inspect_group(work, group):
    endpoints = {
        (address, port): host
        for host in group
        for address in host.addresses
        for port in sorted(work.open_ports.get(address, ()))
    }
    if not endpoints:
        return set()
    name = group[0].value if group[0].is_name else None
    certificates = _ask(work, Tlsx(), endpoints, name)
    pages = {item: host for item, host in endpoints.items() if _may_open(work, host, item[1])}
    websites = _ask(work, Httpx(), pages, name) if pages else {}
    at = timezone.now()
    for host in group:
        seen = [_service(item, certificates, websites) for item, owner in endpoints.items() if owner == host]
        if seen:
            record_observation(
                host=host.value, addresses=host.addresses if host.is_name else None, services=seen, at=at
            )
    return {name for certificate in certificates.values() for name in certificate.names}


def _may_open(work, host, port):
    """Whether the first page may be requested; a web path can be excluded on its own."""
    return check(f'http://{endpoint(host.value, port)}/', work.scan.scope_snapshot, lambda _: host.addresses).allowed


def _ask(work, adapter, endpoints, name):
    limits = Limits(
        seconds=60 + SECONDS_PER_ENDPOINT * len(endpoints),
        requests_per_second=work.scan.settings_snapshot['max_requests_per_second'],
    )
    targets = tuple(endpoint(address, port) for address, port in endpoints)
    run = ToolRun(adapter, StageInput(targets, {'name': name}), limits)
    return {(seen.address, seen.port): seen for seen in run if (seen.address, seen.port) in endpoints}


def _service(item, certificates, websites):
    (address, port), certificate, website = item, certificates.get(item), websites.get(item)
    details = {'certificate': certificate.details(), 'name': 'tls'} if certificate else {}
    if website:
        details |= {'name': website.scheme, 'title': website.title, 'technologies': website.technologies}
        details |= {'product': website.product, 'version': website.version}
    return ServiceSeen(port, address=address, **details)


def _add_hosts(work, names):
    """Scan the subdomains that certificates mention, if the target includes them."""
    if work.target['kind'] != Kind.DOMAIN or not work.target['include_subdomains']:
        return
    hosts = []
    for name in sorted(names):
        try:
            kind, value = normalise(name)
        except ValidationError:
            continue  # such as *.example.com
        decision = check(value, work.scan.scope_snapshot, resolve) if kind == Kind.DOMAIN else None
        if decision and decision.allowed:
            hosts.append(Host(value, decision.addresses))
    scanned = {address for host in work.hosts for address in host.addresses}
    new = [address for host in hosts for address in host.addresses if address not in scanned]
    new = list(dict.fromkeys(new))
    if new and not reserve_more_addresses(work.scan, new):
        hosts, new = [host for host in hosts if scanned.issuperset(host.addresses)], []  # another scan has the rest
    work.hosts += hosts
    if new:
        scan_addresses(work, new)
