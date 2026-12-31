from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = 'Remove audit entries older than the configured retention period (minimum one year).'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute('DELETE FROM audit_expired')
            self.stdout.write(f'Removed {cursor.rowcount} expired audit entries.')
