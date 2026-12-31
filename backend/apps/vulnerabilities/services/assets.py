from apps.vulnerabilities.models import Vulnerability


def move_to_merged_asset(*, source, target, **signal):
    """Called while two assets are merged. Status, deadlines and history stay as they are."""
    Vulnerability.objects.filter(asset=source).update(asset=target)
