from django.core.management.base import BaseCommand

from apps.vulnerabilities.services.workflow import auto_close_due, reopen_expired_risks


class Command(BaseCommand):
    help = 'Close due manual reports and reopen expired risk acceptances'

    def handle(self, *args, **options):
        count = auto_close_due()
        self.stdout.write(f'Reopened {reopen_expired_risks()} expired risks')
        self.stdout.write(self.style.SUCCESS(f'Successfully auto-closed {count} bugs'))
