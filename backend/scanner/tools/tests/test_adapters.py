import json
from datetime import UTC, datetime
from pathlib import Path

from django.test import SimpleTestCase

from scanner.tools import Limits, StageInput
from scanner.tools.dnsx import Dnsx, NameSeen
from scanner.tools.endpoints import endpoint, read_endpoint
from scanner.tools.httpx import Httpx, WebSeen
from scanner.tools.tlsx import Tlsx
from scanner.tools.versions import VERSIONS


def recorded(adapter):
    """What the pinned version printed for a test server. Record it again when the version changes."""
    file = Path(__file__).with_name(f'{adapter.name}-{VERSIONS[adapter.name]["version"]}.jsonl')
    return [adapter.parse_line(line) for line in file.read_text(encoding='utf-8').splitlines()]


def command(adapter, speed=7, **options):
    return adapter.build_command(StageInput(('192.0.2.5:443',), options), Limits(requests_per_second=speed))


class RecordedOutputTests(SimpleTestCase):
    def test_httpx(self):
        plain, tls = recorded(Httpx())
        self.assertEqual(plain, WebSeen('192.0.2.5', 80, 'http', '302 Found', 'nginx', '1.27.5', ('Nginx:1.27.5',)))
        self.assertEqual((tls.title, tls.product, tls.technologies), ('Shop <script>alert(1)</script>', '', ()))

    def test_tlsx(self):
        [seen] = recorded(Tlsx())
        self.assertEqual((seen.address, seen.port, seen.self_signed), ('192.0.2.5', 443, True))
        self.assertEqual(seen.names, ('shop.example.test', '*.example.test'))
        self.assertEqual(seen.expires, datetime(2027, 1, 30, 19, 1, 23, tzinfo=UTC))

    def test_dnsx(self):
        self.assertEqual(recorded(Dnsx()), [NameSeen('shop.example.test', ('192.0.2.5',))])
        self.assertIsNone(Dnsx().parse_line('{"host": "a.test", "status_code": "NXDOMAIN"}'))

    def test_wrong_types_are_refused(self):
        for adapter, line in (
            (Httpx(), '{"input": "192.0.2.5:80", "scheme": "ftp"}'),
            (Httpx(), '{"input": "example.com:80", "scheme": "http"}'),
            (Httpx(), '{"input": "192.0.2.5:80", "scheme": "http", "tech": [1]}'),
            (Tlsx(), '{"host": "192.0.2.5", "port": "443", "not_before": "x", "not_after": "x"}'),
            (Dnsx(), '{"host": "a.test", "a": [1]}'),
        ):
            with self.subTest(line), self.assertRaises(ValueError):
                adapter.parse_line(line)

    def test_server_header(self):
        for header, expected in (
            ('Apache/2.4.41 (Ubuntu) PHP/7', ('Apache', '2.4.41')),
            ('Microsoft-IIS/10.0', ('Microsoft-IIS', '10.0')),
            ('cloudflare', ('cloudflare', '')),
            ('/', ('', '')),
        ):
            line = json.dumps({'input': '192.0.2.5:80', 'scheme': 'http', 'webserver': header})
            seen = Httpx().parse_line(line)
            self.assertEqual((seen.product, seen.version), expected)


class CommandTests(SimpleTestCase):
    def test_no_redirects_updates_or_uploads(self):
        for adapter in (Httpx(), Tlsx(), Dnsx()):
            found = command(adapter, name='a.test', resolvers=['192.0.2.3:53'])
            self.assertIn('-disable-update-check', found)
            self.assertFalse({'-follow-redirects', '-fhr', '-dashboard', '-revoked', '-ct-logs'} & set(found))

    def test_a_website_is_asked_for_by_name_at_the_checked_address(self):
        self.assertIn('Host: a.test', command(Httpx(), name='a.test'))
        self.assertEqual(command(Tlsx(), name='a.test')[command(Tlsx(), name='a.test').index('-sni') + 1], 'a.test')
        self.assertNotIn('-sni', command(Tlsx(), name=None))

    def test_tlsx_keeps_the_speed_limit(self):
        for speed, threads, delay in ((1, '1', '1000ms'), (10, '5', '500ms'), (100, '5', '50ms')):
            found = command(Tlsx(), speed)
            self.assertEqual(found[found.index('-concurrency') + 1], threads)
            self.assertEqual(found[found.index('-delay') + 1], delay)

    def test_endpoints(self):
        for address in ('192.0.2.5', '2001:db8::5'):
            self.assertEqual(read_endpoint(endpoint(address, 443)), (address, 443))
