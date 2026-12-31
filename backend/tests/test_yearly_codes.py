from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from unittest.mock import patch

from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from apps.assets.models import Asset
from apps.vulnerabilities.models import Vulnerability


class YearlyCodeTests(TestCase):
    def test_existing_codes_continue_numerically_past_four_digits(self):
        stem = f'AST-{timezone.now().year}-'
        for suffix in ('9999', '10000'):
            Asset.objects.create(asset_code=stem + suffix, asset_name=suffix, asset_type='api')
        item = Asset.objects.create(asset_name='next', asset_type='api')
        self.assertEqual(item.asset_code, stem + '10001')

    def test_year_and_prefix_have_independent_counters(self):
        with patch('django.utils.timezone.now', return_value=datetime(2025, 12, 31, tzinfo=UTC)):
            asset = Asset.objects.create(asset_name='sample', asset_type='api')
            item = Vulnerability.objects.create(asset=asset, title='sample', bug_type='xss', severity='low')
            self.assertEqual((asset.asset_code, item.vulnerability_code), ('AST-2025-0001', 'VULN-2025-0001'))
        with patch('django.utils.timezone.now', return_value=datetime(2026, 1, 1, tzinfo=UTC)):
            self.assertEqual(Asset.objects.create(asset_name='next', asset_type='api').asset_code, 'AST-2026-0001')

    def test_deletion_does_not_reuse_a_code(self):
        asset = Asset.objects.create(asset_name='first', asset_type='api')
        asset.delete()
        new = Asset.objects.create(asset_name='second', asset_type='api')
        self.assertNotEqual(new.asset_code, asset.asset_code)


class ParallelCodeTests(TransactionTestCase):
    serialized_rollback = True

    def parallel_codes(self, create):
        start = Barrier(20, timeout=15)

        def worker(index):
            try:
                connections['default'].ensure_connection()
                start.wait()
                return create(index)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=20) as pool:
            return list(pool.map(worker, range(20)))

    def test_parallel_assets(self):
        codes = self.parallel_codes(lambda i: Asset.objects.create(asset_name=str(i), asset_type='api').asset_code)
        self.assertEqual(len(set(codes)), 20)

    def test_parallel_vulnerabilities(self):
        asset = Asset.objects.create(asset_name='one', asset_type='api')

        def create(i):
            item = Vulnerability.objects.create(asset=asset, title=str(i), bug_type='xss', severity='low')
            return item.vulnerability_code

        self.assertEqual(len(set(self.parallel_codes(create))), 20)
