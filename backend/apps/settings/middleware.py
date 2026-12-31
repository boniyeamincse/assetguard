from zoneinfo import ZoneInfo

from django.utils import timezone

from .services import get_settings


def site_settings(get_response):
    def middleware(request):
        if not request.user.is_authenticated:
            return get_response(request)
        request.site = get_settings()
        with timezone.override(ZoneInfo(request.site.time_zone)):
            return get_response(request)

    return middleware
