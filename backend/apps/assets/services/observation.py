"""What scans see. They have no signed-in user, so nothing here checks a permission."""

from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.assets.models import Address, Asset, Service
from apps.audit.services import record
from core.utilities.addresses import normalise

from .addresses import KINDS

ATTEMPTS = 3
MAX_TECHNOLOGIES = 50


@dataclass(frozen=True)
class ServiceSeen:
    port: int
    protocol: str = 'tcp'
    name: str = ''
    product: str = ''
    version: str = ''
    title: str = ''
    technologies: tuple[str, ...] = ()
    certificate: dict | None = None
    address: str = ''  # empty: the address that identifies the asset


def _host(text):
    kind, value = normalise(text)
    if kind not in KINDS:
        raise ValueError(f'{value} is not one host')
    return KINDS[kind], value


def _clean(value):
    """Data from a scanned host, which may contain anything, without control characters."""
    if isinstance(value, str):
        return ''.join(c for c in value if c.isprintable()).strip()
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}
    return [_clean(item) for item in value] if isinstance(value, list | tuple) else value


def _text(value, field):
    return _clean(value)[: Service._meta.get_field(field).max_length]


def _identified(value):
    return Address.objects.filter(value=value, identifies=True).values_list('asset_id', flat=True).first()


def _create(kind, value):
    asset = Asset.objects.create(asset_name=value[:200], asset_type='server', origin=Asset.Origin.DISCOVERED)
    Address.objects.create(asset=asset, kind=kind, value=value, identifies=True)
    record(None, 'asset.created', asset, label=asset.asset_code, new={'origin': 'discovered'})
    return asset


def _find_or_create(kind, value):
    for _ in range(ATTEMPTS):
        if pk := _identified(value):
            asset = Asset.objects.select_for_update().filter(pk=pk).first()
            if asset and _identified(value) == pk:  # a merge may have moved the address while this waited
                return asset
            continue
        try:
            with transaction.atomic():
                return _create(kind, value)
        except IntegrityError:
            continue  # another scan has just saved it
    raise RuntimeError('The asset changed too often while it was being saved')


def _seen(item, at):
    """Extend the time between the first and last sighting. Results may arrive in any order."""
    item.first_seen = min(item.first_seen or at, at)
    item.last_seen = max(item.last_seen or at, at)


def _see_address(asset, kind, value, at):
    address = Address.objects.filter(asset=asset, value=value).first() or Address(asset=asset, kind=kind, value=value)
    if address.last_seen is None or at >= address.last_seen:
        address.is_current = True
    _seen(address, at)
    address.save()
    return address


def _describe(service, seen):
    """A scan that learns less does not erase what is known."""
    product = _text(seen.product, 'product')
    if product and product != service.product:
        service.version = ''  # it belonged to the earlier product
    for field in ('name', 'product', 'version', 'title'):
        if text := _text(getattr(seen, field), field):
            setattr(service, field, text)
    if seen.technologies:
        service.technologies = [item[:100] for item in _clean(seen.technologies)][:MAX_TECHNOLOGIES]
    if seen.certificate:
        service.certificate = _clean(seen.certificate)


def _see_service(address, seen, at):
    service = Service.objects.filter(address=address, port=seen.port, protocol=seen.protocol).first()
    if service is None:
        service = Service(address=address, port=seen.port, protocol=seen.protocol)
    if service.last_seen is None or at >= service.last_seen:
        service.is_open = True
        _describe(service, seen)
    _seen(service, at)
    service.save()


@transaction.atomic
def record_observation(*, host, addresses=None, services=(), at=None):
    """Save that a scan saw this IP address or hostname, and return its asset. Saving it again changes only times.

    ``addresses`` are all addresses a hostname has now; earlier ones become history. None means they are unknown.
    Raises ValueError or ValidationError for an address that is not one host. Use one transaction for each host:
    holding several assets could make two scans wait for each other.
    """
    at = at or timezone.now()
    kind, value = _host(host)
    others = dict(_host(text)[::-1] for text in addresses or ())
    asset = _find_or_create(kind, value)  # locked, or new and unknown to others, until the end of the transaction
    seen = {value: _see_address(asset, kind, value, at)}
    for other, other_kind in others.items():
        seen[other] = _see_address(asset, other_kind, other, at)
    if addresses is not None:
        earlier = asset.addresses.filter(kind=Address.Kind.IP, identifies=False, last_seen__lt=at)
        earlier.exclude(value__in=seen).update(is_current=False)
    for service in services:
        address = seen[_host(service.address)[1]] if service.address else seen[value]
        _see_service(address, service, at)
    _seen(asset, at)
    asset.save(update_fields=['first_seen', 'last_seen', 'updated_at'])
    return asset


def record_closed_ports(*, host, address, ports, at):
    """A machine refused connections to these ports. Services that a scan found there earlier are no longer open.

    Only for a refusal. No answer at all may mean that the machine is off, so it says nothing about the service.
    """
    owner = Address.objects.filter(value=_host(host)[1], identifies=True).values('asset')
    services = Service.objects.filter(address__asset__in=owner, address__value=_host(address)[1], is_open=True)
    return services.filter(protocol='tcp', port__in=ports, last_seen__lt=at).update(is_open=False)
