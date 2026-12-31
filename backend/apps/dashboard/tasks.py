from datetime import time

from django.utils import timezone

from apps.settings.services import site_time
from core.jobs import periodic

from .services import take_daily_snapshot


# Time zones differ from UTC by whole quarters of an hour, so one of these runs is at 23:55 everywhere.
@periodic('10,25,40,55 * * * *')
def daily_snapshot():
    with site_time():
        if timezone.localtime().time() >= time(23, 45):
            take_daily_snapshot()
