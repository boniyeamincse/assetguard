"""Whether two targets may contain the same host (SCN-3)."""

from core.utilities.addresses import Kind, network


def _is_inside(name, target):
    return name == target['value'] or (target['include_subdomains'] and name.endswith(f'.{target["value"]}'))


def may_share_a_host(first, second):
    """Compare the ``target`` parts of two scope snapshots.

    A domain and a network are not compared: the addresses of the domain are known only after looking it up. See
    ``scans_share_a_host``.
    """
    if (first['kind'] == Kind.DOMAIN) != (second['kind'] == Kind.DOMAIN):
        return False
    if first['kind'] == Kind.DOMAIN:
        return _is_inside(first['value'], second) or _is_inside(second['value'], first)
    one, other = network(first['value']), network(second['value'])
    return one.version == other.version and one.overlaps(other)


def _covers(target, addresses):
    return target['kind'] != Kind.DOMAIN and any(
        network(address).subnet_of(network(target['value']))
        for address in addresses
        if network(address).version == network(target['value']).version
    )


def scans_share_a_host(first, second):
    """Like ``may_share_a_host``, and with the addresses these scans have looked up."""
    one, other = first.scope_snapshot['target'], second.scope_snapshot['target']
    return (
        may_share_a_host(one, other)
        or _covers(one, second.resolved_addresses)
        or _covers(other, first.resolved_addresses)
        or not set(first.resolved_addresses).isdisjoint(second.resolved_addresses)
    )
