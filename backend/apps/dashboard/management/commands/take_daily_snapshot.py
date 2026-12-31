from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.dashboard.services import take_daily_snapshot
from apps.settings.services import get_settings


class Command(BaseCommand):
    help = 'Capture daily organization and assigned-team totals once per local day.'

    def handle(self, *args, **options):
        with timezone.override(get_settings().time_zone):
            take_daily_snapshot()
