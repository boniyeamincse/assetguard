from apps.assets.models import Asset


def assets_for_report(asset_id=None):
    """All assets, or only the one with the given primary key."""
    if asset_id:
        return Asset.objects.filter(pk=asset_id)
    return Asset.objects.all()
