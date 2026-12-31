from contextvars import ContextVar

from django.conf import settings

from core.utilities import client_address

_origin = ContextVar('origin', default=(None, ''))


def request_origin(request):
    address = client_address(request, allow_proxy=settings.USE_X_FORWARDED_PROTO)
    return address, request.headers.get('User-Agent', '')[:300]


def current_origin():
    """The address and browser behind the current request, or (None, '') outside a request."""
    return _origin.get()


class OriginMiddleware:
    """Remember where a request comes from, so that services can write it to the audit log."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _origin.set(request_origin(request))
        try:
            return self.get_response(request)
        finally:
            _origin.reset(token)
