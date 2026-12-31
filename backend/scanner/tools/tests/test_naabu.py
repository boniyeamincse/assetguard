import shutil
import socket
import subprocess
import time
from contextlib import suppress
from pathlib import Path
from unittest import SkipTest
from uuid import uuid4

from django.conf import settings
from django.test import SimpleTestCase

from scanner.stages.ports import COMMON_PORTS, count_ports
from scanner.tools import Limits, StageInput, ToolRun
from scanner.tools.naabu import Naabu, PortSeen
from scanner.tools.versions import VERSIONS, tool_path

IMAGE = 'python:3.12-slim'
PROGRAM = settings.BASE_DIR / '.tools' / tool_path('naabu').name
SERVER = """
import socket, sys
from threading import Thread
def serve(port):
    server = socket.create_server(('', port))
    while True:
        server.accept()[0].close()
        print(port, flush=True)
for port in (80, 2222): Thread(target=serve, args=(port,)).start()
"""


class AdapterTests(SimpleTestCase):
    def test_recorded_output(self):
        recorded = Path(__file__).with_name(f'naabu-{VERSIONS["naabu"]["version"]}.jsonl').read_text().splitlines()
        found = [Naabu().parse_line(line) for line in recorded]
        self.assertEqual(found, [PortSeen('192.0.2.5', 80, True), PortSeen('192.0.2.5', 81, False)])

    def test_other_output_is_refused(self):
        line = '{"ip": "192.0.2.5", "port": %s, "protocol": "%s", "state": "%s"}'
        for values in ((0, 'tcp', 'open'), (65536, 'tcp', 'open'), ('"80"', 'tcp', 'open'), (80, 'udp', 'open')):
            with self.subTest(values), self.assertRaises(ValueError):
                Naabu().parse_line(line % values)
        with self.assertRaises(ValueError):
            Naabu().parse_line(line % (80, 'tcp', 'filtered'))

    def test_command_uses_connections_the_speed_limit_and_no_service_probes(self):
        command = Naabu().build_command(StageInput(('192.0.2.5',), {'ports': '80'}), Limits(requests_per_second=7))
        self.assertEqual(command[command.index('-scan-type') + 1], 'c')
        self.assertEqual(command[command.index('-rate') + 1], '7')
        self.assertIn('-disable-update-check', command)
        self.assertFalse({'-sV', '-nmap', '-passive', '-dashboard'} & set(command))

    def test_count_ports(self):
        self.assertEqual([count_ports(ports) for ports in ('80', '22,80-90', '1-65535')], [1, 12, 65535])
        ports = [int(end) for part in COMMON_PORTS.split(',') for end in part.split('-')]
        self.assertEqual(ports, sorted(set(ports)))


def docker(*arguments):
    command = [shutil.which('docker') or 'docker', *arguments]
    return subprocess.run(command, capture_output=True, text=True, check=True, timeout=60).stdout.strip()  # noqa: S603


class ContainerTests(SimpleTestCase):
    """The real tool against containers on a network of their own, which has no way out."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not PROGRAM.is_file():
            raise SkipTest('Naabu is not installed; run "make tools"')
        try:
            docker('image', 'inspect', IMAGE)
        except (OSError, subprocess.SubprocessError) as error:
            raise SkipTest(f'Docker or the image {IMAGE} is not available') from error
        cls.network = f'assetguard-test-{uuid4().hex[:8]}'
        docker('network', 'create', '--internal', cls.network)
        cls.addClassCleanup(docker, 'network', 'rm', cls.network)
        cls.scanned, cls.excluded = cls.start(), cls.start()

    @classmethod
    def start(cls):
        name = docker('run', '-d', '--rm', '--network', cls.network, IMAGE, 'python', '-c', SERVER)
        cls.addClassCleanup(docker, 'rm', '-f', name)
        template = f'{{{{(index .NetworkSettings.Networks "{cls.network}").IPAddress}}}}'
        address = docker('inspect', '-f', template, name)
        for _ in range(100):
            with suppress(OSError), socket.create_connection((address, 2222), timeout=1):
                return name, address
            time.sleep(0.1)
        raise AssertionError('The test server did not start')

    def test_finds_ports_and_leaves_other_hosts_alone(self):
        (name, address), (excluded, _) = self.scanned, self.excluded
        before = docker('logs', excluded)
        limits = Limits(seconds=30, requests_per_second=20)
        found = list(ToolRun(Naabu(), StageInput((address,), {'ports': '79-81,2222'}), limits, program=PROGRAM))
        self.assertCountEqual(
            [(item.address, item.port, item.is_open) for item in found],
            [(address, 79, False), (address, 80, True), (address, 81, False), (address, 2222, True)],
        )
        self.assertIn('80', docker('logs', name).split())
        self.assertEqual(docker('logs', excluded), before)
