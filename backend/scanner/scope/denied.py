"""Addresses that no target can include (SCN-2). This list is not a setting, on purpose."""

import ipaddress

DENIED = [
    ipaddress.ip_network(value)
    for value in (
        '0.0.0.0/8',  # this computer
        '127.0.0.0/8',  # loopback
        '169.254.0.0/16',  # link-local, with the metadata service of most clouds
        '224.0.0.0/4',  # multicast
        '255.255.255.255/32',  # broadcast
        '100.100.100.200/32',  # Alibaba Cloud metadata
        '168.63.129.16/32',  # Azure platform service
        '192.0.0.192/32',  # Oracle Cloud metadata
        '::/96',  # unspecified, loopback and old IPv4-compatible addresses
        '64:ff9b:1::/48',  # translation to IPv4 addresses that cannot be read from the address
        'fe80::/10',  # link-local
        'ff00::/8',  # multicast
        'fd00:ec2::254/128',  # AWS metadata
        'fd20:ce::254/128',  # Google Cloud metadata
    )
]
NAT64 = ipaddress.ip_network('64:ff9b::/96')


def with_embedded(address):
    """The address, and the IPv4 addresses that a tunnel or translator would contact for it."""
    found = [address]
    if address.version == 6:
        if address in NAT64:
            found.append(ipaddress.IPv4Address(int(address) & 0xFFFFFFFF))
        if address.sixtofour:
            found.append(address.sixtofour)
        found += address.teredo or ()
    return found
