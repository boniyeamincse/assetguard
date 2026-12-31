from .models import Scan


def visible_scans(user):
    return Scan.objects.allowed(user, 'scans.view').select_related('target', 'profile', 'requested_by')
