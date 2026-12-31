"""The networks of the machine that scans, so that AssetGuard never scans itself."""

import ipaddress
from pathlib import Path

import psutil
from django.conf import settings

INET = ('AF_INET', 'AF_INET6')
CONTAINER_MARKS = ('/.dockerenv', '/run/.containerenv')


def _in_container():
    return any(Path(mark).exists() for mark in CONTAINER_MARKS)


def own_networks():
    """Networks and names for ``own`` in the scope snapshot.

    In a container the whole network is AssetGuard's: the database and proxy are there. On an ordinary machine it is
    the office network, which people want to scan, so only the machine's own addresses count.
    """
    whole = _in_container()
    found = set()
    for addresses in psutil.net_if_addrs().values():
        for item in addresses:
            if item.family.name not in INET:
                continue
            address = ipaddress.ip_address(item.address.split('%')[0])
            if address.is_loopback or address.is_link_local:
                continue  # on the fixed deny list
            bits = address.max_prefixlen
            if whole and item.netmask:
                bits = int(ipaddress.ip_address(item.netmask)).bit_count()
            found.add(str(ipaddress.ip_network((address, bits), strict=False)))
    database = settings.DATABASES['default'].get('HOST', '')
    if database and not database.startswith('/'):  # a path is a local socket
        found.add(database.lower())
    return sorted(found)
