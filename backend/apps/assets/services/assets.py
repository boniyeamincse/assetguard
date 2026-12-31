from django.db import transaction

from apps.assets.models import Asset
from apps.audit.services import differences, record
from core.permissions import require

# URLs, descriptions and infrastructure details do not belong in the log.
FIELDS = ('asset_type', 'project_owner_id', 'software_team_id', 'security_team_id', 'criticality', 'status')


@transaction.atomic
def save_asset(actor, form):
    asset = form.save(commit=False)
    creating = asset.pk is None
    if creating:
        require(actor, 'assets.add')
        asset.created_by = actor
    else:
        before = Asset.objects.select_for_update().get(pk=asset.pk)
        require(actor, 'assets.edit', before)
    asset.save()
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
    record(actor, 'asset.deleted', asset, label=asset.asset_code, old={'status': asset.status})
    asset.delete()
