from django.core.exceptions import ValidationError
from django.db import transaction

from apps.assets.models import Asset
from apps.assets.signals import assets_merged
from apps.audit.services import record
from core.permissions import require


def _join_times(kept, moved):
    first = [item.first_seen for item in (kept, moved) if item.first_seen]
    last = [item.last_seen for item in (kept, moved) if item.last_seen]
    kept.first_seen, kept.last_seen = min(first, default=None), max(last, default=None)


def _is_newer(moved, kept):
    return moved.last_seen is not None and (kept.last_seen is None or moved.last_seen > kept.last_seen)


def _move_service(service, address):
    kept = address.services.filter(port=service.port, protocol=service.protocol).first()
    if kept is None:
        service.address = address
        service.save(update_fields=['address'])
        return
    if _is_newer(service, kept):
        for field in ('name', 'product', 'version', 'title', 'technologies', 'certificate', 'is_open'):
            setattr(kept, field, getattr(service, field))
    _join_times(kept, service)
    kept.save()
    service.delete()


def _move_address(address, target):
    kept = target.addresses.filter(value=address.value).first()
    if kept is None:
        address.asset = target
        address.save(update_fields=['asset'])
        return
    for service in address.services.all():
        _move_service(service, kept)
    kept.is_current |= address.is_current
    kept.identifies |= address.identifies
    _join_times(kept, address)
    address.delete()  # first, because only one address may identify an asset
    kept.save()


@transaction.atomic
def merge_assets(*, actor, source_id, target_id):
    """Two records of one machine become one. The source keeps its code and history, and is retired.

    Its addresses move too, so the next scan updates the target.
    """
    if source_id == target_id:
        raise ValidationError('Choose two different assets.')
    locked = Asset.objects.allowed(actor, 'assets.view').select_for_update().order_by('pk')
    assets = {asset.pk: asset for asset in locked.filter(pk__in=(source_id, target_id))}
    if len(assets) != 2:
        raise Asset.DoesNotExist
    source, target = assets[source_id], assets[target_id]
    require(actor, 'assets.retire', source)
    require(actor, 'assets.edit', target)
    if source.merged_into_id or target.status == 'retired':
        raise ValidationError('A retired or merged asset cannot be part of this.')
    for address in source.addresses.all():
        _move_address(address, target)
    assets_merged.send(sender=Asset, source=source, target=target)
    _join_times(target, source)
    target.save(update_fields=['first_seen', 'last_seen', 'updated_at'])
    old = source.status
    source.status, source.merged_into = 'retired', target
    source.save(update_fields=['status', 'merged_into', 'updated_at'])
    record(
        actor,
        'asset.merged',
        source,
        label=source.asset_code,
        old={'status': old},
        new={'status': 'retired', 'merged_into': target.asset_code},
    )
    return target
