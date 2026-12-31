"""Whether two targets may contain the same host (SCN-3)."""

from core.utilities.addresses import Kind, network


def _is_inside(name, target):
    return name == target['value'] or (target['include_subdomains'] and name.endswith(f'.{target["value"]}'))


def may_share_a_host(first, second):
    """Compare the ``target`` parts of two scope snapshots.

    A domain and a network are not compared: the addresses of the domain are known only after looking it up, so the
    stage that does this must compare them.
    """
    if (first['kind'] == Kind.DOMAIN) != (second['kind'] == Kind.DOMAIN):
        return False
    if first['kind'] == Kind.DOMAIN:
        return _is_inside(first['value'], second) or _is_inside(second['value'], first)
    one, other = network(first['value']), network(second['value'])
    return one.version == other.version and one.overlaps(other)
