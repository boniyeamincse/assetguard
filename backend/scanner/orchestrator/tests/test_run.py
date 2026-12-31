from collections import namedtuple
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase
from django.utils import timezone

from apps.scans import services
from apps.scans.constants import RUN_SCAN
from apps.scans.tests.test_services import ScanTestCase
from core import jobs
from scanner.orchestrator import own_networks, run, run_scan
from scanner.stages import StageFailed
from scanner.tasks import run as job


class RunTests(ScanTestCase):
    def run_with(self, scan=None, **stages):
        self.calls = []
        found = {name: lambda scan, name=name: self.calls.append(name) for name in ('scope', 'resolve', 'ports')}
        found |= {name: lambda scan, name=name: self.calls.append(name) for name in ('services', 'save')}
        scan = scan or self.request(self.approved())
        with mock.patch.dict(run.STAGES, {**found, **stages}, clear=True):
            run_scan(scan.pk)
        scan.refresh_from_db()
        return scan

    def test_all_stages(self):
        scan = self.run_with()
        self.assertEqual((scan.status, len(self.calls)), ('completed', 5))
        self.run_with(scan)
        self.assertEqual(self.calls, [], 'a second run of the job does nothing')

    def test_a_failed_stage_makes_the_scan_partial_and_is_explained(self):
        def fail(error):
            def stage(scan):
                raise error

            return stage

        scan = self.run_with(services=fail(StageFailed('The tool stopped.')))
        self.assertEqual((scan.status, self.calls), ('partial', ['scope', 'resolve', 'ports']))
        self.assertEqual(scan.stages.get(name='services').error_summary, 'The tool stopped.')
        self.assertEqual(scan.stages.get(name='save').status, 'skipped')

        with self.assertLogs('scanner', 'ERROR'):
            scan = self.run_with(self.request(scan.target), services=fail(ValueError('password hunter2')))
        self.assertEqual(scan.status, 'partial')
        self.assertNotIn('hunter2', scan.stages.get(name='services').error_summary)

    def test_a_scan_without_tools_never_looks_complete(self):
        scan = self.request(self.approved())
        with mock.patch.dict(run.STAGES, clear=True):
            run_scan(scan.pk)
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'failed')
        self.assertIn('cannot do this yet', scan.stages.first().error_summary)

    def test_cancel_stops_before_the_next_stage(self):
        def cancel(work):
            services.request_cancel(actor=self.karim, scan_id=work.scan.pk)

        scan = self.run_with(resolve=cancel)
        self.assertEqual((scan.status, self.calls), ('cancelled', ['scope']))

    def test_a_scan_that_must_wait_is_queued_again(self):
        self.running()
        scan = self.request(self.approved('10.0.0.7'))
        with mock.patch('scanner.tasks.start_named') as queue:
            job(scan_id=scan.pk)
        self.assertEqual(queue.call_args.args, (jobs.SCANS, RUN_SCAN))
        self.assertEqual(queue.call_args.kwargs['scan_id'], scan.pk)
        self.assertGreater(queue.call_args.kwargs['at'], timezone.now())
        scan.refresh_from_db()
        self.assertEqual(scan.status, 'queued')

    def test_a_scan_that_must_wait_after_a_lookup_starts_again_later(self):
        self.running()
        scan = self.request(self.approved('a.example.com', include_resolved_ips=True))
        answer = [(None, None, None, None, ('10.0.0.7', 0))]
        with (
            mock.patch('scanner.stages.addresses.socket.getaddrinfo', return_value=answer),
            mock.patch('scanner.tasks.start_named') as queue,
        ):
            job(scan_id=scan.pk)
        queue.assert_called_once()
        scan.refresh_from_db()
        self.assertEqual((scan.status, scan.started_at, scan.resolved_addresses), ('queued', None, []))
        self.assertEqual(set(scan.stages.values_list('status', 'started_at')), {('pending', None)})


class OwnNetworkTests(SimpleTestCase):
    def own(self, container, host='db'):
        Address = namedtuple('Address', 'family address netmask')
        four, six, other = (SimpleNamespace(name=name) for name in ('AF_INET', 'AF_INET6', 'AF_PACKET'))
        interfaces = {
            'lo': [Address(four, '127.0.0.1', '255.0.0.0')],
            'eth0': [
                Address(four, '172.18.0.5', '255.255.0.0'),
                Address(six, 'fe80::1%eth0', 'ffff:ffff:ffff:ffff::'),
                Address(six, '2001:db8::5', 'ffff:ffff:ffff:ffff::'),
                Address(other, '02:42:ac:12:00:05', None),
            ],
        }
        databases = {'default': {'HOST': host}}
        with (
            mock.patch.object(own_networks.psutil, 'net_if_addrs', return_value=interfaces),
            mock.patch.object(own_networks, '_in_container', return_value=container),
            mock.patch.object(own_networks, 'settings', SimpleNamespace(DATABASES=databases)),
        ):
            return own_networks.own_networks()

    def test_container_protects_its_whole_network(self):
        self.assertEqual(self.own(True), ['172.18.0.0/16', '2001:db8::/64', 'db'])

    def test_machine_protects_only_itself(self):
        self.assertEqual(self.own(False, '10.0.0.3'), ['10.0.0.3', '172.18.0.5/32', '2001:db8::5/128'])
        self.assertNotIn('/var/run/postgresql', self.own(False, '/var/run/postgresql'))
