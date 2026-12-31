from unittest import mock

from apps.assets.models import Address, Asset, Service
from apps.scans.tests.test_services import ScanTestCase
from apps.targets.models import Exclusion
from scanner.orchestrator import run_scan
from scanner.stages import ports
from scanner.tools import ToolFailed
from scanner.tools.naabu import PortSeen
from scanner.tools.versions import VERSIONS


class FakeRun:
    """Stands in for ToolRun: answers from ``network`` and remembers what it was asked to contact."""

    network = {}
    contacted = []
    error = None

    def __init__(self, adapter, inputs, limits):
        self.adapter, self.inputs, self.limits = adapter, inputs, limits

    def __iter__(self):
        self.contacted.extend(self.inputs.targets)
        for address in self.inputs.targets:
            for port, is_open in self.network.get(address, {}).items():
                yield PortSeen(address, port, is_open)
        if self.error:
            raise self.error


class DiscoveryTests(ScanTestCase):
    def scan(self, target, network=None, *, names=None, error=None):
        scan = self.request(target)
        run = type('Run', (FakeRun,), {'network': network or {}, 'contacted': [], 'error': error})

        def look_up(name, *arguments, **options):
            return [(None, None, None, None, (address, 0)) for address in (names or {})[name.rstrip('.')]]

        with (
            mock.patch.object(ports, 'ToolRun', run),
            mock.patch('scanner.stages.addresses.socket.getaddrinfo', side_effect=look_up),
            mock.patch('scanner.orchestrator.run.own_networks', return_value=[]),
        ):
            run_scan(scan.pk)
        scan.refresh_from_db()
        self.contacted = run.contacted
        return scan

    def stage(self, scan, name):
        return scan.stages.get(name=name)

    def test_hosts_with_open_ports_become_assets(self):
        network = {'10.0.0.1': {22: True, 80: False}, '10.0.0.2': {80: False}}
        scan = self.scan(self.approved('10.0.0.0/29'), network)
        self.assertEqual(list(Asset.objects.values_list('asset_name', flat=True)), ['10.0.0.1'])
        self.assertEqual(Service.objects.get().port, 22)
        self.assertEqual(self.contacted, [f'10.0.0.{number}' for number in range(1, 7)])
        stage = self.stage(scan, 'ports')
        self.assertEqual((stage.status, stage.done, stage.total), ('completed', 6, 6))
        self.assertEqual(scan.tool_versions, {'naabu': VERSIONS['naabu']['version']})
        self.assertEqual(scan.status, 'partial', 'services are not recognised before step 2.8')

    def test_a_refused_connection_closes_the_service(self):
        target = self.approved('10.0.0.1')
        self.scan(target, {'10.0.0.1': {22: True, 80: True}})
        self.scan(target, {'10.0.0.1': {22: True, 80: False}})
        self.assertEqual(dict(Service.objects.values_list('port', 'is_open')), {22: True, 80: False})
        self.scan(target, {})
        self.assertTrue(Service.objects.get(port=22).is_open, 'no answer is not a refusal')

    def test_excluded_hosts_are_never_given_to_the_tool(self):
        target = self.approved('10.0.0.0/29')
        Exclusion.objects.create(target=target, kind='cidr', value='10.0.0.4/30', reason='x')
        self.scan(target)
        self.assertEqual(self.contacted, ['10.0.0.1', '10.0.0.2', '10.0.0.3'])
        Exclusion.objects.create(target=target, kind='cidr', value='10.0.0.0/24', reason='x')
        scan = self.scan(target)
        self.assertEqual((self.contacted, scan.status), ([], 'failed'))
        self.assertIn('Nothing is left', self.stage(scan, 'scope').error_summary)

    def test_a_domain_is_one_asset_with_its_addresses(self):
        target = self.approved('a.example.com', include_resolved_ips=True)
        scan = self.scan(target, {'8.8.4.4': {443: True}}, names={'a.example.com': ['8.8.8.8', '8.8.4.4']})
        asset = Asset.objects.get()
        self.assertEqual(asset.asset_name, 'a.example.com')
        self.assertEqual(asset.addresses.count(), 3)
        self.assertEqual(Service.objects.get().address, Address.objects.get(value='8.8.4.4'))
        self.assertEqual(scan.resolved_addresses, ['8.8.8.8', '8.8.4.4'])

    def test_a_domain_that_points_to_a_forbidden_address_is_not_contacted(self):
        target = self.approved('a.example.com', include_resolved_ips=True)
        scan = self.scan(target, names={'a.example.com': ['8.8.8.8', '127.0.0.1']})
        self.assertEqual((self.contacted, scan.status), ([], 'failed'))
        self.assertIn('127.0.0.1', self.stage(scan, 'resolve').error_summary)

    def test_results_before_a_failure_are_kept(self):
        scan = self.scan(self.approved('10.0.0.1'), {'10.0.0.1': {22: True}}, error=ToolFailed('It stopped.'))
        self.assertEqual((scan.status, self.stage(scan, 'ports').error_summary), ('failed', 'It stopped.'))
        self.assertTrue(Asset.objects.exists())

    def test_an_address_the_tool_was_not_given_is_ignored(self):
        answer = mock.patch.object(FakeRun, '__iter__', lambda run: iter([PortSeen('10.9.9.9', 22, True)]))
        with answer, self.assertLogs('scanner', 'WARNING'):
            self.scan(self.approved('10.0.0.1'))
        self.assertFalse(Asset.objects.exists())

    def test_cancel_stops_before_the_next_batch(self):
        calls = iter([False, False, False, False, True, True])  # asked before each batch
        with (
            mock.patch.object(ports, 'BATCH_SECONDS', 0),
            mock.patch('scanner.stages.ports.is_cancel_requested', side_effect=lambda pk: next(calls)),
        ):
            scan = self.scan(self.approved('10.0.0.0/28'))
        self.assertEqual(len(self.contacted), 4)
        self.assertEqual(self.stage(scan, 'ports').done, 4)

    def test_a_scan_that_would_take_weeks_is_refused(self):
        scan = self.scan(self.approved('10.0.0.0/16', max_requests_per_second=1))
        self.assertEqual((self.contacted, scan.status), ([], 'failed'))
        self.assertIn('days at the speed limit', self.stage(scan, 'ports').error_summary)

    def test_the_speed_limit_of_the_target_reaches_the_tool(self):
        with mock.patch.object(ports, '_scan') as scan:
            self.scan(self.approved('10.0.0.1', max_requests_per_second=3))
        self.assertEqual(scan.call_args.args[1].limits.requests_per_second, 3)
