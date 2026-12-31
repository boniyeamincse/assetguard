from ipaddress import ip_address

from django.conf import settings


def client_address(request, *, allow_proxy=True):
    """The visitor's IP address, or None when it is not known.

    Visitors can write anything in X-Forwarded-For. Only the last entry, added
    by our own proxy, can be trusted, and only when there is a proxy.
    """
    address = request.META.get('REMOTE_ADDR', '')
    if allow_proxy and settings.USE_X_FORWARDED_FOR:
        address = request.META.get('HTTP_X_FORWARDED_FOR', address).split(',')[-1]
    try:
        return str(ip_address(address.strip()))
    except ValueError:
        return None
