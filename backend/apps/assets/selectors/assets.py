from django.db.models import Prefetch

from apps.assets.models import Asset

from .risk import by_team


def with_vulnerabilities(assets, user, team=None):
    """Load what the counts and risk score need: only vulnerabilities this user may see."""
    vulnerabilities = Asset._meta.get_field('vulnerabilities').related_model.objects  # assets cannot import that module
    visible = vulnerabilities.allowed(user, 'vulnerabilities.view')
    visible = by_team(visible, user, team)
    return assets.prefetch_related(Prefetch('vulnerabilities', visible, to_attr='visible_vulnerabilities'))


def visible_assets(user):
    return with_vulnerabilities(Asset.objects.allowed(user, 'assets.view'), user)
