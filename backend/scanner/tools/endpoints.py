"""An IP address with a port, as tools read and write it."""

import ipaddress


def endpoint(address, port):
    return f'[{address}]:{port}' if ':' in address else f'{address}:{port}'


def read_endpoint(text):
    """Raises ValueError."""
    address, _, port = text.rpartition(':')
    return str(ipaddress.ip_address(address.strip('[]'))), int(port)
