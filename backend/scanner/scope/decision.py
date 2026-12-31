"""The scope decision. It uses no database, and no network except through the resolver it is given.

The snapshot is plain data, saved with the scan (see ``apps.targets.selectors.scope_snapshot``):

- ``target``: the scanned target, with ``kind``, ``value``, ``include_subdomains`` and ``include_resolved_ips``
- ``approved``: every other approved address and range, which a name in the target may point to
- ``exclusions``: ``kind``, ``value`` and ``target``, also those of other targets
- ``own``: networks and names of AssetGuard itself
"""

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError

from core.utilities.addresses import Kind, network, normalise

from .denied import DENIED, with_embedded
from .paths import is_inside

MAX_LENGTH = 8192


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    # The addresses that were checked. Connect to these: a second lookup of the name may give another answer.
    addresses: tuple[str, ...] = ()


class Refused(Exception):
    pass


def check(address_or_url, snapshot, resolve=None):
    """Whether this address, name or web address may be contacted now.

    ``resolve`` takes a name and returns all its addresses. Without it, names are refused. Ask again for each
    redirect, link and new connection.
    """
    try:
        host, path = _split(address_or_url)
        kind, value = _host(host)
        if kind == Kind.DOMAIN:
            _check_name(value, snapshot)
            addresses = _lookup(value, resolve)
        else:
            addresses = [ipaddress.ip_address(value)]
            _require(_contains(snapshot['target'], kind, value), f'{value} is not part of the target.')
        for address in addresses:
            _check_address(address, snapshot)
            if kind == Kind.DOMAIN:
                _check_answer(value, address, snapshot)
        if path is not None:
            _check_path(path, value, kind, addresses, snapshot)
    except Refused as refusal:
        return Decision(False, str(refusal))
    return Decision(True, 'Part of the approved target.', tuple(str(address) for address in addresses))


def _require(condition, reason):
    if not condition:
        raise Refused(reason)


def _split(text):
    """The host and, for a web address, its path. Refuses anything that programs may read in different ways."""
    readable = text.isprintable() and not any(character.isspace() or character == '\\' for character in text)
    _require(text and readable and len(text) <= MAX_LENGTH, 'This is not a valid address.')
    if '://' not in text:
        return text, None
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError as error:
        raise Refused('This is not a valid web address.') from error
    _require(parts.scheme in ('http', 'https'), 'Only http and https addresses are allowed.')
    _require(parts.hostname and '@' not in parts.netloc and port != 0, 'This is not a valid web address.')
    _require('[' not in parts.netloc or ':' in parts.hostname, 'This is not a valid web address.')
    return parts.hostname, parts.path


def _host(host):
    try:
        kind, value = normalise(host)
    except ValidationError as error:
        raise Refused(' '.join(error.messages)) from error
    _require(kind != Kind.CIDR and '/' not in host, 'Check one address at a time.')
    return kind, value


def _is_name_in(name, domain):
    return name == domain or name.endswith(f'.{domain}')


def _contains(target, kind, value):
    if (kind == Kind.DOMAIN) != (target['kind'] == Kind.DOMAIN):
        return False
    if kind == Kind.DOMAIN:
        return value == target['value'] or (target['include_subdomains'] and _is_name_in(value, target['value']))
    return _is_in(ipaddress.ip_address(value), target['value'])


def _is_in(address, value):
    return address in network(value)


def _check_name(name, snapshot):
    _require(name not in snapshot['own'], f'{name} is AssetGuard itself and is never scanned.')
    _require(_contains(snapshot['target'], Kind.DOMAIN, name), f'{name} is not part of the target.')
    for exclusion in snapshot['exclusions']:
        if exclusion['kind'] == 'domain':
            _require(not _is_name_in(name, exclusion['value']), f'{name} is excluded.')


def _lookup(name, resolve):
    _require(resolve, f'{name} was not looked up.')
    try:
        # network() also turns IPv4 inside IPv6 into IPv4, and refuses unusual spellings.
        found = [network(answer) for answer in resolve(name)]
    except (OSError, ValueError) as error:
        raise Refused(f'{name} could not be looked up.') from error
    _require(found and all(item.num_addresses == 1 for item in found), f'{name} has no usable address.')
    return list(dict.fromkeys(item.network_address for item in found))


def _check_address(address, snapshot):
    own = [value for value in snapshot['own'] if _is_network(value)]
    for contacted in with_embedded(address):
        denied = any(contacted in item for item in DENIED) or any(_is_in(contacted, value) for value in own)
        _require(not denied, f'{address} is never scanned: it is on the fixed deny list or belongs to AssetGuard.')
        for exclusion in snapshot['exclusions']:
            if exclusion['kind'] in ('ip', 'cidr'):
                _require(not _is_in(contacted, exclusion['value']), f'{address} is excluded.')


def _is_network(value):
    try:
        network(value)
    except ValueError:
        return False
    return True


def _check_answer(name, address, snapshot):
    """Whether a name in the target may lead to this address."""
    if any(_is_in(address, value) for value in snapshot['approved']):
        return
    public = all(item.is_global for item in with_embedded(address))
    _require(public, f'{name} points to {address}, a private address that is not in an approved target.')
    _require(
        snapshot['target']['include_resolved_ips'],
        f'{name} points to {address}, and the target does not include the addresses behind the domain.',
    )


def _check_path(path, host, kind, addresses, snapshot):
    for exclusion in snapshot['exclusions']:
        if exclusion['kind'] != 'path':
            continue
        owner = exclusion['target']
        concerned = _contains(owner, kind, host) or any(_contains(owner, Kind.IP, str(item)) for item in addresses)
        _require(not (concerned and is_inside(path, exclusion['value'])), 'This web path is excluded.')
