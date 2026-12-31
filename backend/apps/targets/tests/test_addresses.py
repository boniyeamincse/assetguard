from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.targets.addresses import normalise_target


class NormaliseTests(SimpleTestCase):
    def test_different_spellings_have_one_form(self):
        for kind, value, spellings in [
            ('ip', '10.0.0.5', ['10.0.0.5', ' 10.0.0.5 ', '10.0.0.5/32', '::ffff:10.0.0.5', '::ffff:a00:5/128']),
            ('ip', '2001:db8::1', ['2001:db8::1', '2001:DB8:0:0:0:0:0:1', '2001:db8::1/128']),
            ('cidr', '10.0.0.0/24', ['10.0.0.0/24', '10.0.0.77/24', '10.0.0.0/255.255.255.0', '::ffff:10.0.0.0/120']),
            ('cidr', '2001:db8::/112', ['2001:db8::/112', '2001:db8::5/112']),
            ('domain', 'example.com', ['example.com', 'EXAMPLE.com', 'example.com.', 'example。com']),
            ('domain', 'xn--bcher-kva.example', ['bücher.example', 'BÜCHER.example', 'xn--bcher-kva.example']),
            ('domain', 'xn--fa-hia.example', ['XN--FA-HIA.example']),
        ]:
            for text in spellings:
                with self.subTest(text=text):
                    self.assertEqual(normalise_target(text), (kind, value))

    def test_refused(self):
        for text in [
            '',
            'server',
            'http://example.com',
            'example.com/admin',
            '*.example.com',
            'exa mple.com',
            'a..example.com',
            '-a.example.com',
            'a_b.example.com',
            f'{"a" * 64}.example.com',
            '.'.join(['a' * 60] * 5),
            '--script=x.example.com',
            'faß.example',
            'example.com;id',
            # addresses in unusual forms
            '127.1',
            '0x7f.0.0.1',
            '0x7f.0x1',
            '2130706433',
            '010.0.0.1',
            '10.0.0.256',
            'fe80::1%eth0',
            '10.0.0.0/33',
            # never a target
            '127.0.0.1',
            '::1',
            '::ffff:127.0.0.1',
            '169.254.169.254',
            'fe80::1',
            '224.0.0.1',
            '0.0.0.0/32',
            'app.localhost',
        ]:
            with self.subTest(text=text), self.assertRaises(ValidationError):
                normalise_target(text)

    def test_largest_ranges(self):
        for text in ('10.0.0.0/16', '2001:db8::/112'):
            self.assertEqual(normalise_target(text), ('cidr', text))
        for text in ('10.0.0.0/15', '2001:db8::/111', '0.0.0.0/0', '::/0', '::ffff:0:0/96'):
            with self.subTest(text=text), self.assertRaisesMessage(ValidationError, 'too large'):
                normalise_target(text)
