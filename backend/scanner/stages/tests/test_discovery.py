from datetime import UTC, datetime
from unittest import mock

from django.urls import reverse

from apps.assets.models import Address, Asset, Service
from apps.scans.tests.test_services import ScanTestCase
from apps.targets.models import Exclusion
from scanner.orchestrator import run_scan
from scanner.stages import addresses, ports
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

    def __init__(self, adapter, inputs, limits):
        self.adapter, self.inputs, self.limits = adapter, inputs, limits

    def __iter__(self):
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


class DiscoveryTests(ScanTestCase):
    def scan(self, target, network=None, *, names=None, error=None, **answers):
        scan = self.request(target)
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
            mock.patch.object(ports, 'ToolRun', run),
            mock.patch.object(stages, 'ToolRun', run),
            mock.patch.object(addresses, 'ToolRun', run),
            mock.patch('scanner.stages.addresses.socket.getaddrinfo', side_effect=look_up),
            mock.patch('scanner.orchestrator.run.own_networks', return_value=[]),
        ):
            run_scan(scan.pk)
        scan.refresh_from_db()
        self.contacted, self.asked = run.contacted, run.asked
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

    def test_cancel_stops_before_the_next_batch(self):
        calls = iter([False, False, False, False, True])  # asked before each batch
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

    def names(self):
        return sorted(Asset.objects.values_list('asset_name', flat=True))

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
            with self.assertRaises(stages.StageFailed):
                addresses._resolvers()
