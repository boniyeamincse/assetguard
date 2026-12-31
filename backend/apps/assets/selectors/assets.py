from django.db.models import Prefetch

from apps.assets.models import Asset


def with_vulnerabilities(assets, user):
    """Load what the counts and risk score need: only vulnerabilities this user may see."""
    vulnerabilities = Asset._meta.get_field('vulnerabilities').related_model.objects  # assets cannot import that module
    visible = vulnerabilities.allowed(user, 'vulnerabilities.view')
    return assets.prefetch_related(Prefetch('vulnerabilities', visible, to_attr='visible_vulnerabilities'))


def visible_assets(user):
    return with_vulnerabilities(Asset.objects.allowed(user, 'assets.view'), user)
