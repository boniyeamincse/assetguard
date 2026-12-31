from django.db import connection
from django.test import TestCase


class DatabaseTests(TestCase):
    def test_tests_use_the_same_database_as_production(self):
        self.assertEqual(connection.vendor, 'postgresql')
        self.assertEqual(connection.Database.__name__, 'psycopg')
