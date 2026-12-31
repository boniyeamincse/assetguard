"""The addresses a person enters on the asset form."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.assets.models import Address
from core.utilities.addresses import Kind, normalise

KINDS = {Kind.IP: Address.Kind.IP, Kind.DOMAIN: Address.Kind.HOSTNAME}


def typed_addresses(domain, server_ip):
    """The usable addresses in these two fields, which accept any text. The first one identifies the asset."""
    found = {}
    for text in (domain, server_ip):
        try:
            kind, value = normalise(text)
        except ValidationError:
            continue
        if kind in KINDS:
            found.setdefault(value, KINDS[kind])
    return found


def claim(address):
    """Let this address identify its asset, unless it already identifies another one."""
    address.identifies = True
    try:
        with transaction.atomic():
            address.save()
    except IntegrityError:
        address.identifies = False


def update_typed(asset, old, new):
    """Apply a change of the form fields. ``old`` and ``new`` come from ``typed_addresses``."""
    if old == new:
        return
    asset.addresses.filter(value__in=old.keys() - new.keys()).update(is_current=False, identifies=False)
    for position, (value, kind) in enumerate(new.items()):
        address, created = Address.objects.get_or_create(asset=asset, value=value, defaults={'kind': kind})
        address.is_current = True
        if position and address.last_seen is None:
            address.identifies = False  # with a domain, the IP address may be shared
        address.save()
        if not position and not address.identifies:
            claim(address)
