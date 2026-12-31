import json

from django.test import override_settings

from apps.targets import services
from apps.targets.selectors import scope_snapshot
from apps.targets.tests.test_services import TargetTestCase
from scanner.scope import check


class SnapshotTests(TargetTestCase):
    """The data saved by the targets module gives the right decisions."""

    def snapshot(self, target):
        return json.loads(json.dumps(scope_snapshot(self.fresh(target))))

    def exclude(self, target, address):
        services.add_exclusion(actor=self.karim, target_id=target.pk, address=address, reason='x')

    def allowed(self, address, snapshot, answer='8.8.8.8'):
        return check(address, snapshot, resolve=lambda name: [answer]).allowed

    @override_settings(OWN_NETWORKS=['10.0.0.5', '10.0.0.77/28'], SITE_URL='https://Guard.example.com:8443')
    def test_network(self):
        target = self.add()
        self.exclude(target, '10.0.0.9')
        self.exclude(target, '/admin')
        larger = self.add('10.0.0.0/16')
        self.exclude(larger, '10.0.0.10')
        snapshot = self.snapshot(target)
        self.assertEqual(snapshot['own'], ['10.0.0.5/32', '10.0.0.64/28', 'guard.example.com'])
        self.assertTrue(self.allowed('http://10.0.0.7/', snapshot))
        for address in ('10.0.0.5', '10.0.0.65', '10.0.0.9', '10.0.0.10', '10.0.1.1', 'http://10.0.0.7/admin'):
            with self.subTest(address=address):
                self.assertFalse(self.allowed(address, snapshot))

    def test_a_domain_uses_other_targets_only_while_they_are_approved(self):
        site, office = self.add('example.com'), self.add()
        self.assertFalse(self.allowed('example.com', self.snapshot(site), '10.0.0.7'))
        self.approve(office)
        before = self.snapshot(site)
        self.assertTrue(self.allowed('example.com', before, '10.0.0.7'))
        services.revoke_target(actor=self.root, target_id=office.pk, note='x')
        self.assertFalse(self.allowed('example.com', self.snapshot(site), '10.0.0.7'))
        self.assertTrue(self.allowed('example.com', before, '10.0.0.7'))  # a saved snapshot does not change

    def test_query_count(self):
        target = self.add()
        for number in range(5):
            self.exclude(self.add(f'10.{number + 1}.0.0/24'), f'10.{number + 1}.0.1')
        with self.assertNumQueries(2):
            scope_snapshot(target)

    @override_settings(OWN_NETWORKS=['office'])
    def test_a_mistake_in_the_own_networks_is_an_error(self):
        with self.assertRaises(ValueError):
            scope_snapshot(self.add())
