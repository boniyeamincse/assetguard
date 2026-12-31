"""One standard form for each address, so that different spellings cannot be taken for different hosts."""

import ipaddress
import re

from django.core.exceptions import ValidationError
from django.db import models

LABEL = re.compile(r'(?!-)[a-z0-9-]{1,63}(?<!-)')
# Python's IDNA codec follows the 2003 standard, which turns these into other letters and so into another domain.
AMBIGUOUS = re.compile('[\u00df\u1e9e\u03c2\u200c\u200d]')


class Kind(models.TextChoices):
    IP = 'ip', 'IP address'
    CIDR = 'cidr', 'Network range'
    DOMAIN = 'domain', 'Domain'


def network(value):
    """The network for an address or range. An IPv4 address written as IPv6 becomes IPv4. Raises ValueError."""
    if '%' in value:
        raise ValueError('Scoped addresses are not supported')
    found = ipaddress.ip_network(value, strict=False)
    mapped = found.network_address.ipv4_mapped if found.version == 6 else None
    if mapped and found.prefixlen >= 96:
        found = ipaddress.ip_network((mapped, found.prefixlen - 96), strict=False)
    return found


def _domain(text):
    if '*' in text:
        raise ValidationError('Enter the domain without "*" and choose "Include subdomains".')
    if AMBIGUOUS.search(text):
        raise ValidationError('Enter this domain in its "xn--" form. Its letters can be read in two ways.')
    try:
        name = text.encode('idna').decode('ascii').lower().removesuffix('.')
        for label in name.split('.'):
            if label.startswith('xn--'):
                label[4:].encode('ascii').decode('punycode')
    except UnicodeError as error:
        raise ValidationError(f'"{text}" is not a valid address or domain.') from error
    labels = name.split('.')
    # A name that ends in a number is an address in an unusual form, such as 127.1 or 0x7f.1.
    unusual = re.fullmatch(r'\d+|0x[0-9a-f]*', labels[-1])
    if len(name) > 253 or unusual or not all(LABEL.fullmatch(label) for label in labels):
        raise ValidationError(f'"{text}" is not a valid address or domain.')
    if len(labels) < 2:
        raise ValidationError('Enter a full domain, such as example.com.')
    return name


def normalise(text):
    """The kind and standard form of an IP address, range or domain. Raises ValidationError."""
    text = text.strip()
    if '://' in text:
        raise ValidationError('Enter only the address or domain, without "http://" or a path.')
    try:
        found = network(text)
    except ValueError:
        if '/' in text:
            raise ValidationError(f'"{text}" is not a valid network range, such as 10.0.0.0/24.') from None
        return Kind.DOMAIN, _domain(text)
    if found.num_addresses == 1:
        return Kind.IP, str(found.network_address)
    return Kind.CIDR, str(found)
