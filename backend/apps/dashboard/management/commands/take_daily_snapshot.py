from django.core.management.base import BaseCommand

from apps.dashboard.services import take_daily_snapshot
from apps.settings.services import site_time


class Command(BaseCommand):
    help = 'Capture daily organization and assigned-team totals once per local day.'

    def handle(self, *args, **options):
        with site_time():
            take_daily_snapshot()
