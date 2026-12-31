from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.assets.models import Asset
from apps.assets.selectors.assets import visible_assets
from apps.vulnerabilities.models import Vulnerability


class AssetTests(TestCase):
    def test_codes_are_sequential(self):
        codes = [Asset.objects.create(asset_name=name, asset_type='api').asset_code for name in 'ab']
        self.assertTrue(codes[0].startswith('AST-'))
        self.assertTrue(codes[0].endswith('-0001'))
        self.assertTrue(codes[1].endswith('-0002'))

    def test_risk_score_counts_open_vulnerabilities_only(self):
        asset = Asset.objects.create(asset_name='a', asset_type='api')
        for severity, status in (('critical', 'new'), ('high', 'triaged'), ('critical', 'closed')):
            Vulnerability.objects.create(
                asset=asset, title='t', description='d', bug_type='xss', severity=severity, status=status
            )
        admin = get_user_model().objects.create_superuser('admin', 'admin@example.com', 'x')
        asset = visible_assets(admin).get()
        self.assertEqual(asset.calculate_risk_score(), 17)
        self.assertEqual(asset.get_risk_rating(), 'Medium Risk')
