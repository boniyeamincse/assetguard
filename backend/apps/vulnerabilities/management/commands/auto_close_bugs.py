from django.core.management.base import BaseCommand

from apps.vulnerabilities.services.workflow import auto_close_due


class Command(BaseCommand):
    help = 'Auto-close bugs that have been resolved for 10 days'

    def handle(self, *args, **options):
        count = auto_close_due()
        self.stdout.write(self.style.SUCCESS(f'Successfully auto-closed {count} bugs'))
