from django.core.management.base import BaseCommand

from apps.settings.services import site_time
from apps.vulnerabilities.services.workflow import remind_auto_close


class Command(BaseCommand):
    help = 'Remind assigned users of reports that auto-close within a day. The worker does this every hour.'

    def handle(self, *args, **options):
        with site_time():
            count = remind_auto_close()
        self.stdout.write(self.style.SUCCESS(f'Sent {count} auto-close reminders'))
