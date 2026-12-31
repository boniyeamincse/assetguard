from datetime import UTC, datetime, time, timedelta
from unittest import mock

from django.test import SimpleTestCase
from django.urls import reverse

from apps.assets.models import Address, Asset, Service
from apps.scans import services
from apps.scans.models import Scan
from apps.scans.tests.test_services import ScanTestCase
from apps.targets.models import Exclusion
from scanner.orchestrator import run_scan
from scanner.stages import addresses, ports, work
from scanner.stages import services as stages
from scanner.tools import ToolFailed
from scanner.tools.dnsx import NameSeen
from scanner.tools.endpoints import read_endpoint
from scanner.tools.httpx import WebSeen
from scanner.tools.naabu import PortSeen
from scanner.tools.tlsx import CertificateSeen
from scanner.tools.versions import VERSIONS

NOW = datetime(2027, 1, 1, tzinfo=UTC)
DOMAIN = {'include_subdomains': True, 'include_resolved_ips': True}


def certificate(address, port, names=()):
    return CertificateSeen(address, port, 'CN=x', 'CN=y', tuple(names), NOW, NOW, True, 'tls13')


class FakeRun:
    """Stands in for ToolRun: answers from ``network`` and remembers what it was asked to contact."""

    network = {}
    names = {}
    wildcard = ()
    certificates = {}  # names, by address
    contacted = []
    asked = []  # (tool, option "name", targets)
    error = None

    def __init__(self, adapter, inputs, limits, tick):
        self.adapter, self.inputs, self.limits, self.tick = adapter, inputs, limits, tick

    def __iter__(self):
        self.tick()
        self.asked.append((self.adapter.name, self.inputs.options.get('name'), self.inputs.targets))
        return getattr(self, self.adapter.name)()

    def dnsx(self):
        for name in self.inputs.targets:
            if addresses := self.names.get(name, self.wildcard):
                yield NameSeen(name, tuple(addresses))

    def tlsx(self):
        for address, port in map(read_endpoint, self.inputs.targets):
            if port == 443:
                yield certificate(address, port, self.certificates.get(address, ()))

    def httpx(self):
        for address, port in map(read_endpoint, self.inputs.targets):
            if port in (80, 443):
                scheme = 'https' if port == 443 else 'http'
                yield WebSeen(address, port, scheme, '<b>Shop</b>', 'nginx', '1.27', ('Nginx:1.27', 'jQuery'))

    def naabu(self):
        self.contacted.extend(self.inputs.targets)
        for address in self.inputs.targets:
            for port, is_open in self.network.get(address, {}).items():
                yield PortSeen(address, port, is_open)
        if self.error:
            raise self.error


class DiscoveryTestCase(ScanTestCase):
    seconds_between_pulses = 0  # look for a cancellation at every chance

    def scan(self, target, network=None, *, names=None, error=None, **answers):
        return self.run_scan(self.request(target), network, names=names, error=error, **answers)

    def run_scan(self, scan, network=None, *, names=None, error=None, **answers):
        run = type(
            'Run',
            (FakeRun,),
            {'network': network or {}, 'names': names or {}, 'contacted': [], 'asked': [], 'error': error, **answers},
        )

        def look_up(name, *arguments, **options):
            if name.rstrip('.') not in (names or {}):
                raise OSError('unknown name')
            return [(None, None, None, None, (address, 0)) for address in names[name.rstrip('.')]]

        with (
            mock.patch.object(work, 'PULSE', self.seconds_between_pulses),
            mock.patch.object(ports, 'ToolRun', run),
            mock.patch.object(stages, 'ToolRun', run),
            mock.patch.object(addresses, 'ToolRun', run),
            mock.patch('scanner.stages.addresses.socket.getaddrinfo', side_effect=look_up),
            mock.patch('scanner.orchestrator.run.own_networks', return_value=[]),
        ):
            try:
                run_scan(scan.pk)
            finally:
                self.contacted, self.asked = run.contacted, run.asked
        scan.refresh_from_db()
        return scan

    def stage(self, scan, name):
        return scan.stages.get(name=name)

    def names(self):
        return sorted(Asset.objects.values_list('asset_name', flat=True))


class DiscoveryTests(DiscoveryTestCase):
    def test_hosts_with_open_ports_become_assets(self):
        network = {'10.0.0.1': {22: True, 80: False}, '10.0.0.2': {80: False}}
        scan = self.scan(self.approved('10.0.0.0/29'), network)
        self.assertEqual(list(Asset.objects.values_list('asset_name', flat=True)), ['10.0.0.1'])
        self.assertEqual(Service.objects.get().port, 22)
        self.assertEqual(self.contacted, [f'10.0.0.{number}' for number in range(1, 7)])
        stage = self.stage(scan, 'ports')
        self.assertEqual((stage.status, stage.done, stage.total), ('completed', 6, 6))
        self.assertEqual(scan.tool_versions, {name: VERSIONS[name]['version'] for name in ('naabu', 'tlsx', 'httpx')})
        self.assertEqual(scan.status, 'completed')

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
        answer = mock.patch.object(FakeRun, 'naabu', lambda run: iter([PortSeen('10.9.9.9', 22, True)]))
        with answer, self.assertLogs('scanner', 'WARNING'):
            self.scan(self.approved('10.0.0.1'))
        self.assertFalse(Asset.objects.exists())

    def test_cancel_stops_during_a_batch(self):
        target = self.approved('10.0.0.0/28')

        def cancel(run):
            yield PortSeen('10.0.0.1', 22, True)
            Scan.objects.update(cancel_requested_at=NOW)
            run.tick()
            yield PortSeen('10.0.0.2', 22, True)

        with mock.patch.object(FakeRun, 'naabu', cancel):
            scan = self.scan(target)
        self.assertEqual((scan.status, self.names()), ('cancelled', ['10.0.0.1']))
        self.assertIn('was cancelled', self.stage(scan, 'ports').error_summary)

    def test_a_scan_that_would_take_weeks_is_refused(self):
        self.seconds_between_pulses = 3  # as in a real scan: there are 65,534 addresses
        scan = self.scan(self.approved('10.0.0.0/16', max_requests_per_second=1))
        self.assertEqual((self.contacted, scan.status), ([], 'failed'))
        self.assertIn('days at the speed limit', self.stage(scan, 'ports').error_summary)

    def test_the_speed_limit_of_the_target_reaches_the_tool(self):
        with mock.patch.object(ports, '_scan') as scan:
            self.scan(self.approved('10.0.0.1', max_requests_per_second=3))
        self.assertEqual(scan.call_args.args[1].limits.requests_per_second, 3)

    def test_websites_and_certificates_are_saved_and_escaped(self):
        self.scan(self.approved('10.0.0.1'), {'10.0.0.1': {22: True, 443: True}})
        web, ssh = Service.objects.get(port=443), Service.objects.get(port=22)
        self.assertEqual((web.name, web.product, web.version), ('https', 'nginx', '1.27'))
        self.assertEqual((web.certificate['issuer'], web.certificate_expires), ('CN=y', NOW))
        self.assertEqual((ssh.name, ssh.technologies, ssh.certificate), ('', [], None))
        self.assertIn(('httpx', None, ('10.0.0.1:22', '10.0.0.1:443')), self.asked)
        self.client.force_login(self.root)
        page = self.client.get(reverse('assets:asset_detail', args=[Asset.objects.get().pk]))
        self.assertContains(page, '&lt;b&gt;Shop&lt;/b&gt;')
        self.assertContains(page, 'Nginx:1.27, jQuery')
        self.assertContains(page, 'expires 1 Jan 2027')

    def test_an_excluded_first_page_is_not_requested(self):
        target = self.approved('10.0.0.1')
        Exclusion.objects.create(target=target, kind='path', value='/', reason='x')
        self.scan(target, {'10.0.0.1': {443: True}})
        self.assertEqual([tool for tool, _, _ in self.asked], ['naabu', 'tlsx'])

    def test_subdomains_become_assets_of_their_own(self):
        names = {'example.com': ['8.8.8.8'], 'www.example.com': ['8.8.8.8'], 'mail.example.com': ['8.8.4.4']}
        target = self.approved('example.com', **DOMAIN)
        Exclusion.objects.create(target=target, kind='domain', value='mail.example.com', reason='x')
        self.scan(target, {'8.8.8.8': {80: True}, '8.8.4.4': {80: True}}, names=names)
        self.assertEqual(self.names(), ['example.com', 'www.example.com'])
        self.assertEqual(self.contacted, ['8.8.8.8'], 'once, and nothing of the excluded name')
        self.assertIn(('httpx', 'www.example.com', ('8.8.8.8:80',)), self.asked)

    def test_a_domain_that_answers_for_every_name_does_not_create_an_asset_for_each(self):
        names = {'example.com': ['8.8.8.8'], 'mail.example.com': ['8.8.4.4']}
        network = {'8.8.8.8': {80: True}, '8.8.4.4': {80: True}}
        self.scan(self.approved('example.com', **DOMAIN), network, names=names, wildcard=['8.8.8.8'])
        self.assertEqual(self.names(), ['example.com', 'mail.example.com'])

    def test_subdomains_are_looked_for_only_if_the_target_includes_them(self):
        names = {'example.com': ['8.8.8.8'], 'www.example.com': ['8.8.8.8']}
        found = {'8.8.8.8': ['www.example.com']}
        target = self.approved('example.com', include_resolved_ips=True)
        self.scan(target, {'8.8.8.8': {443: True}}, names=names, certificates=found)
        self.assertEqual(self.names(), ['example.com'])
        self.assertNotIn('dnsx', [tool for tool, _, _ in self.asked])

    def test_names_in_certificates_are_scanned_if_they_belong_to_the_target(self):
        names = {'example.com': ['8.8.8.8'], 'odd.example.com': ['8.8.4.4'], 'other.org': ['1.1.1.1']}
        network = {address: {443: True} for address in ('8.8.8.8', '8.8.4.4', '1.1.1.1')}
        found = {'8.8.8.8': ['*.example.com', 'ODD.example.com', 'other.org', 'gone.example.com', 'bad name']}
        scan = self.scan(self.approved('example.com', **DOMAIN), network, names=names, certificates=found)
        self.assertEqual(self.names(), ['example.com', 'odd.example.com'])
        self.assertEqual(self.contacted, ['8.8.8.8', '8.8.4.4'])
        self.assertEqual((scan.status, scan.resolved_addresses), ('completed', ['8.8.8.8', '8.8.4.4']))
        stage = self.stage(scan, 'services')
        self.assertEqual((stage.done, stage.total), (2, 2))

    def test_a_certificate_name_on_a_busy_address_is_left_out(self):
        self.running(self.approved('8.8.4.4'))
        names = {'example.com': ['8.8.8.8'], 'odd.example.com': ['8.8.4.4']}
        network = {'8.8.8.8': {443: True}, '8.8.4.4': {443: True}}
        found = {'8.8.8.8': ['odd.example.com']}
        scan = self.scan(self.approved('example.com', **DOMAIN), network, names=names, certificates=found)
        self.assertEqual((scan.status, self.contacted, self.names()), ('completed', ['8.8.8.8'], ['example.com']))

    def test_only_the_dns_servers_of_this_machine_are_asked(self):
        file = mock.Mock()
        file.read_text.return_value = (
            '# x\nnameserver 10.0.0.2\nnameserver fd00::2\nnameserver fe80::1%eth0\nsearch a.b\n'
        )
        with mock.patch.object(addresses, 'RESOLVERS', file):
            self.assertEqual(addresses._resolvers(), ['10.0.0.2:53', '[fd00::2]:53'])
            file.read_text.return_value = ''
            with self.assertRaises(work.StageFailed):
                addresses._resolvers()


class Killed(BaseException):
    """Like the end of the process: nothing after it runs, except what ``finally`` does."""


class RecoveryTests(DiscoveryTestCase):
    names_of = {'example.com': ['8.8.8.8'], 'www.example.com': ['8.8.4.4'], 'odd.example.com': ['9.9.9.9']}
    world = {
        'network': {address: {80: True, 443: True} for address in ('8.8.8.8', '8.8.4.4', '9.9.9.9')},
        'names': names_of,
        'certificates': {'8.8.8.8': ['odd.example.com']},
    }

    def kill_at(self, scan, call):
        """Run until the tool with this number starts. Returns whether it came that far."""
        started = []

        def iterate(run):
            started.append(run)
            if len(started) == call:
                raise Killed
            run.contacted.extend(run.inputs.targets if run.adapter.name == 'naabu' else ())
            return original(run)

        original = FakeRun.__iter__
        with mock.patch.object(FakeRun, '__iter__', iterate):
            try:
                self.run_scan(scan, **self.world)
            except Killed:
                return True
        return False

    def recover(self, scan):
        Scan.objects.filter(pk=scan.pk, status='running').update(heartbeat_at=NOW - timedelta(days=900))
        return services.recover_scans()

    def everything(self):
        found = Service.objects.order_by('address__asset__asset_name', 'address__value', 'port')
        return list(found.values_list('address__asset__asset_name', 'address__value', 'port', 'name', 'is_open'))

    def test_a_worker_killed_at_any_tool_loses_and_repeats_nothing(self):
        target = self.approved('example.com', **DOMAIN)
        self.assertEqual(self.scan(target, **self.world).status, 'completed')
        expected, calls = self.everything(), len(self.asked)
        self.assertEqual((len(expected), calls), (6, 10))
        for call in range(1, calls + 1):
            with self.subTest(call=call):
                Asset.objects.all().delete()
                scan = self.request(target)
                self.assertTrue(self.kill_at(scan, call))
                self.assertEqual(self.recover(scan), 1)
                scan.refresh_from_db()
                self.assertEqual(scan.status, 'queued')
                scan = self.run_scan(scan, **self.world)
                self.assertEqual((scan.status, scan.recoveries, scan.checkpoint), ('completed', 1, {}))
                self.assertEqual(self.everything(), expected)

    def test_finished_parts_are_not_scanned_again(self):
        scan = self.request(self.approved('10.0.0.0/29'))
        with mock.patch.object(ports, 'BATCH_SECONDS', 60):  # two addresses at a time
            self.world = {'network': {'10.0.0.1': {80: True}}}
            self.assertTrue(self.kill_at(scan, 2))
            first = self.contacted
            self.recover(scan)
            scan = self.run_scan(scan, **self.world)
        self.assertTrue(first)
        self.assertEqual(sorted({*first, *self.contacted}), [f'10.0.0.{number}' for number in range(1, 7)])
        self.assertFalse(set(first) & set(self.contacted))
        self.assertEqual((scan.status, self.stage(scan, 'ports').done), ('completed', 6))
        self.assertEqual(Service.objects.get().name, 'http', 'ports found before the stop are recognised after it')

    def test_an_exclusion_added_meanwhile_counts(self):
        target = self.approved('example.com', **DOMAIN)
        scan = self.request(target)
        self.assertTrue(self.kill_at(scan, 4))
        Exclusion.objects.create(target=target, kind='domain', value='www.example.com', reason='x')
        self.recover(scan)
        self.run_scan(scan, **self.world)
        self.assertNotIn('www.example.com', [name for _, name, _ in self.asked])

    def test_a_scan_that_stops_the_scanner_again_and_again_ends(self):
        scan = self.request(self.approved('example.com', **DOMAIN))
        for _ in range(3):
            self.assertTrue(self.kill_at(scan, 1))
            self.assertEqual(self.recover(scan), 1)
        self.assertTrue(self.kill_at(scan, 1))
        self.assertEqual(self.recover(scan), 0)
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'failed')
        self.assertIn('several times', self.stage(scan, 'resolve').error_summary)

    def test_a_scan_pauses_when_the_scan_times_end_and_continues(self):
        target = self.approved('example.com', **DOMAIN)
        scan = self.request(target)

        def close(run):
            type(target).objects.update(scan_window_start=time(0, 0), scan_window_end=time(0, 1))
            run.tick()

        with mock.patch.object(FakeRun, 'tlsx', close), self.assertRaises(services.NotYet) as wait:
            self.run_scan(scan, **self.world)
        self.assertGreater(wait.exception.at, NOW)
        scan.refresh_from_db()
        self.assertEqual((scan.status, scan.recoveries), ('queued', 0))
        self.assertEqual(self.stage(scan, 'ports').status, 'completed')
        started = scan.started_at
        type(target).objects.update(scan_window_start=None, scan_window_end=None)
        scan = self.run_scan(scan, **self.world)
        self.assertEqual((scan.status, scan.started_at), ('completed', started))
        self.assertNotIn('8.8.8.8', self.contacted, 'its ports are known')

    def test_a_scanner_that_lost_the_scan_changes_nothing(self):
        scan = self.request(self.approved('10.0.0.1'))

        def another(run):
            Scan.objects.update(run_number=99)
            run.tick()

        with mock.patch.object(FakeRun, 'naabu', another), self.assertLogs('scanner', 'WARNING'):
            self.run_scan(scan)
        late = Scan.objects.get()
        late.run_number = 1
        services.finish_scan(late)
        stage = self.stage(late, 'services')
        stage.scan = late
        self.assertFalse(services.start_stage(stage))
        scan.refresh_from_db()
        self.assertEqual((scan.status, self.stage(scan, 'ports').status), ('running', 'running'))

    def test_only_stopped_scans_are_recovered(self):
        self.running()
        self.assertEqual(services.recover_scans(), 0)
        waiting = self.request(self.approved('10.9.0.1'))
        Scan.objects.filter(pk=waiting.pk).update(queued_at=NOW - timedelta(days=900))
        with mock.patch('core.jobs.is_waiting', return_value=True):
            self.assertEqual(services.recover_scans(), 0)
        self.assertEqual(services.recover_scans(), 1, 'its job was lost')

    def test_a_cancelled_scan_whose_scanner_stopped_ends(self):
        scan = self.running()
        services.request_cancel(actor=self.karim, scan_id=scan.pk)
        self.assertEqual(self.recover(scan), 0)
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'cancelled')


class PartsTests(SimpleTestCase):
    def test_split_ports(self):
        self.assertEqual(list(ports.split_ports('22,80-83', 3)), [('22-22,80-81', 81), ('82-83', 83)])
        self.assertEqual(list(ports.split_ports('22,80-83', 3, after=81)), [('82-83', 83)])

    def test_every_port_of_every_address_once_wherever_it_stops(self):
        addresses = [f'10.0.0.{number}' for number in (2, 9, 10)]
        for speed in (1, 100):  # some ports at a time, and some addresses at a time
            with mock.patch.object(ports, 'BATCH_SECONDS', 6):
                whole = list(ports._parts(list(addresses), '1-7', speed, None))
                for stop in range(1, len(whole)):
                    rest = list(ports._parts(list(addresses), '1-7', speed, whole[stop - 1][2]))
                    self.assertEqual(whole[:stop] + rest, whole)
            probes = [(address, some) for batch, some, _ in whole for address in batch]
            self.assertEqual(sum(ports.count_ports(some) for _, some in probes), 21)
