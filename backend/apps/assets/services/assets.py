from django.core.exceptions import ValidationError
from django.db import transaction

from apps.assets.models import Asset
from apps.audit.services import differences, record
from core.permissions import require

from .addresses import typed_addresses, update_typed

# URLs, descriptions and infrastructure details do not belong in the log.
FIELDS = ('asset_type', 'project_owner_id', 'software_team_id', 'security_team_id', 'criticality', 'status')


@transaction.atomic
def save_asset(actor, form):
    asset = form.save(commit=False)
    creating = asset.pk is None
    before = None
    if creating:
        require(actor, 'assets.add')
        asset.created_by = actor
    else:
        before = Asset.objects.select_for_update().get(pk=asset.pk)
        require(actor, 'assets.edit', before)
    asset.save()
    old_addresses = typed_addresses(before.domain, before.server_ip) if before else {}
    update_typed(asset, old_addresses, typed_addresses(asset.domain, asset.server_ip))
    values = {key: getattr(asset, key) for key in FIELDS}
    if creating:
        record(actor, 'asset.created', asset, label=asset.asset_code, new=values)
    else:
        old, new = differences(before, values)
        if form.has_changed() or new:
            record(
                actor, 'asset.updated', asset, label=asset.asset_code, old=old, new=new or {'fields': form.changed_data}
            )
    return asset


@transaction.atomic
def delete_asset(actor, pk):
    asset = Asset.objects.select_for_update().get(pk=pk)
    require(actor, 'assets.retire', asset)
    if asset.vulnerabilities.exists():
        raise ValidationError('This asset has vulnerabilities. Retire it instead, so that they are kept.')
    record(actor, 'asset.deleted', asset, label=asset.asset_code, old={'status': asset.status})
    asset.delete()


@transaction.atomic
def retire_asset(actor, pk):
    """Take an asset out of use and keep its vulnerabilities and history."""
    asset = Asset.objects.select_for_update().get(pk=pk)
    require(actor, 'assets.retire', asset)
    if asset.status == 'retired':
        return
    old, asset.status = asset.status, 'retired'
    asset.save(update_fields=['status', 'updated_at'])
    record(actor, 'asset.retired', asset, label=asset.asset_code, old={'status': old}, new={'status': 'retired'})
