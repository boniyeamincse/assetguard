"""The rules of "Staying in scope" in docs/security/scanner-security.md. Nothing here uses the network."""

import json

from django.test import SimpleTestCase

from scanner.scope import check

PUBLIC, OTHER_PUBLIC = '8.8.8.8', '1.1.1.1'


def spec(kind, value, subdomains=False, resolved=False):
    return {'kind': kind, 'value': value, 'include_subdomains': subdomains, 'include_resolved_ips': resolved}


def scope(target, *, approved=(), exclusions=(), own=()):
    """``exclusions`` are (kind, value), or (kind, value, target) for one that belongs to another target."""
    rows = [
        {'kind': kind, 'value': value, 'target': other[0] if other else target} for kind, value, *other in exclusions
    ]
    snapshot = {'target': target, 'approved': list(approved), 'exclusions': rows, 'own': list(own)}
    return json.loads(json.dumps(snapshot))  # it is stored as JSON


NETWORK = spec('cidr', '10.0.0.0/24')
SITE = spec('domain', 'example.com', resolved=True)
WIDE_SITE = spec('domain', 'example.com', subdomains=True, resolved=True)


class ScopeTestCase(SimpleTestCase):
    def decide(self, address, snapshot, *answers):
        return check(address, snapshot, resolve=lambda name: answers)

    def assertAllowed(self, address, snapshot, *answers):
        decision = self.decide(address, snapshot, *answers)
        self.assertTrue(decision.allowed, f'{address}: {decision.reason}')
        return decision

    def assertRefused(self, address, snapshot, *answers, reason=''):
        decision = self.decide(address, snapshot, *answers)
        self.assertFalse(decision.allowed, address)
        self.assertEqual(decision.addresses, ())
        self.assertIn(reason, decision.reason)
        self.assertTrue(decision.reason)


class AddressTests(ScopeTestCase):
    def test_only_addresses_of_the_target(self):
        snapshot = scope(NETWORK)
        for address in ('10.0.0.0', '10.0.0.7', '10.0.0.255', 'http://10.0.0.7:8080/a?b#c', 'HTTPS://10.0.0.7'):
            with self.subTest(address=address):
                self.assertAllowed(address, snapshot)
        for address in ('10.0.1.0', '9.255.255.255', 'http://10.0.1.7/', '2001:db8::1'):
            with self.subTest(address=address):
                self.assertRefused(address, snapshot, reason='not part of the target')

    def test_the_checked_address_is_returned(self):
        self.assertEqual(self.assertAllowed('http://10.0.0.7/', scope(NETWORK)).addresses, ('10.0.0.7',))

    def test_ipv4_inside_ipv6(self):
        snapshot = scope(NETWORK, exclusions=[('ip', '10.0.0.9')])
        self.assertEqual(self.assertAllowed('::ffff:10.0.0.7', snapshot).addresses, ('10.0.0.7',))
        self.assertAllowed('http://[::ffff:a00:7]/', snapshot)
        self.assertRefused('::ffff:10.0.0.9', snapshot, reason='excluded')
        self.assertRefused('::ffff:10.0.1.7', snapshot)

    def test_ipv6(self):
        snapshot = scope(spec('cidr', '2001:db8::/112'), exclusions=[('ip', '2001:db8::9')])
        self.assertAllowed('2001:DB8:0::7', snapshot)
        self.assertAllowed('http://[2001:db8::7]:8443/', snapshot)
        self.assertRefused('2001:db8:0:0:0:0:0:9', snapshot, reason='excluded')
        self.assertRefused('http://[2001:db8::7%25eth0]/', snapshot)

    def test_other_ways_to_write_an_address_are_refused(self):
        """Tools read these in different ways, so none of them is allowed."""
        everything = scope(spec('cidr', '0.0.0.0/0'))
        for host in [
            '167772167',
            '0xa000007',
            '012.0.0.7',
            '0xa.0.0.7',
            '10.7',
            '10.0.7',
            '10.0.0.7.',
            '10.0.0.7:80',
            '１０.0.0.7',
            '10。0。0。7',
            '10.0.0.0/24',
            '10.0.0.7,10.0.0.8',
            '10.0.0.1-20',
        ]:
            for address in (host, f'http://{host}/' if '/' not in host and ':' not in host else host):
                with self.subTest(address=address):
                    self.assertRefused(address, everything)


class DenyListTests(ScopeTestCase):
    DENIED = [
        '0.0.0.0',  # noqa: S104 - an address to refuse, not to listen on
        '0.1.2.3',
        '127.0.0.1',
        '127.9.9.9',
        '169.254.169.254',
        '224.0.0.1',
        '239.255.255.250',
        '255.255.255.255',
        '100.100.100.200',
        '168.63.129.16',
        '192.0.0.192',
        '::',
        '::1',
        '::127.0.0.1',
        '::ffff:127.0.0.1',
        '::ffff:169.254.169.254',
        '64:ff9b::127.0.0.1',
        '64:ff9b::a9fe:a9fe',
        '64:ff9b:1::1',
        '2002:7f00:1::1',
        '2002:a9fe:a9fe::1',
        '2001:0:4136:e378:8000:63bf:80ff:fffe',
        'fe80::1',
        'ff02::1',
        'fd00:ec2::254',
        'fd20:ce::254',
    ]

    def test_no_target_can_include_them(self):
        for address in self.DENIED:
            everything = scope(spec('cidr', '::/0' if ':' in address and '::ffff:' not in address else '0.0.0.0/0'))
            for text in (address, f'http://[{address}]/' if ':' in address else f'http://{address}/'):
                with self.subTest(address=text):
                    self.assertRefused(text, everything, reason='never')

    def test_no_name_can_point_to_them(self):
        snapshot = scope(SITE, approved=['0.0.0.0/0', '::/0'])
        for address in self.DENIED:
            with self.subTest(address=address):
                self.assertRefused('example.com', snapshot, address, reason='never')

    def test_own_networks_and_services(self):
        snapshot = scope(NETWORK, own=['10.0.0.128/25', 'guard.example.com'])
        self.assertAllowed('10.0.0.7', snapshot)
        self.assertRefused('10.0.0.130', snapshot, reason='never')
        snapshot = scope(WIDE_SITE, own=['8.8.8.0/24', 'guard.example.com'])
        self.assertRefused('guard.example.com', snapshot, OTHER_PUBLIC, reason='never')
        self.assertRefused('example.com', snapshot, PUBLIC, reason='never')

    def test_a_snapshot_without_own_networks_is_an_error(self):
        snapshot = scope(NETWORK)
        del snapshot['own']
        with self.assertRaises(KeyError):
            check('10.0.0.7', snapshot)


class DomainTests(ScopeTestCase):
    def test_names(self):
        for name in ('example.com', 'EXAMPLE.com', 'example.com.', 'https://Example.com./a', 'http://example.com:8080'):
            with self.subTest(name=name):
                self.assertAllowed(name, scope(SITE), PUBLIC)
        for name in ('www.example.com', 'notexample.com', 'example.com.evil.test', 'com', 'example.org', 'localhost'):
            with self.subTest(name=name):
                self.assertRefused(name, scope(SITE), PUBLIC)

    def test_subdomains(self):
        for name in ('www.example.com', 'a.b.example.com.', 'example.com'):
            self.assertAllowed(name, scope(WIDE_SITE), PUBLIC)
        for name in ('notexample.com', 'example.com.evil.test'):
            self.assertRefused(name, scope(WIDE_SITE), PUBLIC, reason='not part of the target')

    def test_international_names(self):
        snapshot = scope(spec('domain', 'xn--bcher-kva.example', resolved=True))
        self.assertAllowed('http://BÜCHER.example/', snapshot, PUBLIC)

    def test_resolved_addresses_need_permission(self):
        closed = spec('domain', 'example.com')
        self.assertRefused('example.com', scope(closed), PUBLIC, reason=PUBLIC)
        self.assertRefused('example.com', scope(closed, approved=['8.8.4.0/24']), PUBLIC)
        self.assertAllowed('example.com', scope(closed, approved=['8.8.8.0/24']), PUBLIC)

    def test_private_addresses_need_their_own_target(self):
        for address in ('10.0.0.7', '172.16.0.1', '192.168.1.1', '100.64.0.1', 'fd00::1', '::ffff:10.0.0.7'):
            with self.subTest(address=address):
                self.assertRefused('example.com', scope(SITE), address, reason='private')
        self.assertAllowed('example.com', scope(SITE, approved=['10.0.0.0/24']), '10.0.0.7')

    def test_one_wrong_address_refuses_the_name(self):
        """A tool may use any of the addresses."""
        for wrong in ('10.0.0.7', '127.0.0.1', 'nonsense', '127.1'):
            with self.subTest(wrong=wrong):
                self.assertRefused('example.com', scope(SITE), PUBLIC, wrong)

    def test_names_without_an_answer(self):
        def fail(name):
            raise OSError('no answer')

        self.assertRefused('example.com', scope(SITE))
        self.assertFalse(check('example.com', scope(SITE), resolve=fail).allowed)
        self.assertFalse(check('example.com', scope(SITE)).allowed)

    def test_changing_answers(self):
        """Each check asks once, judges that answer, and hands it over so that the caller can use exactly it."""
        answers, asked = iter([[PUBLIC], ['169.254.169.254'], [OTHER_PUBLIC]]), []

        def resolve(name):
            asked.append(name)
            return next(answers)

        decisions = [check('https://EXAMPLE.com./', scope(SITE), resolve=resolve) for _ in range(3)]
        self.assertEqual([decision.addresses for decision in decisions], [(PUBLIC,), (), (OTHER_PUBLIC,)])
        self.assertEqual(asked, ['example.com'] * 3)

    def test_names_outside_the_scope_are_not_looked_up(self):
        def resolve(name):
            raise AssertionError('looked up')

        snapshot = scope(WIDE_SITE, exclusions=[('domain', 'mail.example.com')])
        for name in ('example.org', 'mail.example.com'):
            self.assertFalse(check(name, snapshot, resolve=resolve).allowed)

    def test_an_address_is_not_part_of_a_domain(self):
        self.assertRefused(PUBLIC, scope(SITE, approved=['8.8.8.0/24']), reason='not part of the target')

    def test_a_name_is_not_part_of_a_network(self):
        self.assertRefused('server.example.com', scope(NETWORK), '10.0.0.7', reason='not part of the target')


class ExclusionTests(ScopeTestCase):
    def test_addresses_and_ranges(self):
        snapshot = scope(NETWORK, exclusions=[('ip', '10.0.0.9'), ('cidr', '10.0.0.64/26')])
        self.assertAllowed('10.0.0.8', snapshot)
        for address in ('10.0.0.9', '10.0.0.64', 'http://10.0.0.127/'):
            self.assertRefused(address, snapshot, reason='excluded')

    def test_names(self):
        snapshot = scope(WIDE_SITE, exclusions=[('domain', 'mail.example.com'), ('ip', PUBLIC)])
        self.assertAllowed('example.com', snapshot, OTHER_PUBLIC)
        self.assertAllowed('notmail.example.com', snapshot, OTHER_PUBLIC)
        for name in ('mail.example.com', 'MAIL.example.com.', 'old.mail.example.com'):
            self.assertRefused(name, snapshot, OTHER_PUBLIC, reason='excluded')
        self.assertRefused('www.example.com', snapshot, OTHER_PUBLIC, PUBLIC, reason='excluded')

    def test_an_address_hidden_in_ipv6(self):
        snapshot = scope(spec('cidr', '::/0'), exclusions=[('ip', PUBLIC)])
        self.assertRefused('64:ff9b::8.8.8.8', snapshot, reason='excluded')
        self.assertRefused('2002:808:808::1', snapshot, reason='excluded')

    def test_overlapping_targets(self):
        """An exclusion of one target also counts when another target includes the same address."""
        larger = spec('cidr', '10.0.0.0/16')
        self.assertRefused('10.0.0.9', scope(NETWORK, exclusions=[('ip', '10.0.0.9', larger)]), reason='excluded')
        snapshot = scope(SITE, approved=['10.0.0.0/24'], exclusions=[('ip', '10.0.0.9', NETWORK)])
        self.assertAllowed('example.com', snapshot, '10.0.0.7')
        self.assertRefused('example.com', snapshot, '10.0.0.9', reason='excluded')

    def test_paths(self):
        snapshot = scope(SITE, exclusions=[('path', '/admin'), ('path', '/Shop/pay/?x=1')])
        for path in ('', '/', '/administrator', '/x/admin', '/?next=/admin', '/shop', '/#/admin'):
            with self.subTest(path=path):
                self.assertAllowed(f'http://example.com{path}', snapshot, PUBLIC)
        self.assertAllowed('example.com', snapshot, PUBLIC)
        for path in [
            '/admin',
            '/admin/',
            '/admin/users?id=1',
            '/ADMIN',
            '//admin',
            '/./admin',
            '/x/../admin',
            '/admin/../x',
            '/%61dmin',
            '/%2561dmin',
            '/%2fadmin',
            '/x/%2e%2e/admin',
            '/admin;a=1/users',
            '/x;a/../admin',
            '/shop/pay',
            '/shop/pay/now',
            '/' + '%25' * 1 + '25' * 30 + '61dmin',
        ]:
            with self.subTest(path=path):
                self.assertRefused(f'http://example.com{path}', snapshot, PUBLIC, reason='excluded')

    def test_an_exclusion_typed_in_an_unusual_way(self):
        for typed in ('//admin', '/%61dmin/', '/x/../admin', '/admin;a', '/admin#top'):
            with self.subTest(typed=typed):
                snapshot = scope(SITE, exclusions=[('path', typed)])
                self.assertRefused('http://example.com/admin/x', snapshot, PUBLIC, reason='excluded')
                self.assertAllowed('http://example.com/other', snapshot, PUBLIC)

    def test_the_whole_website(self):
        snapshot = scope(SITE, exclusions=[('path', '/')])
        for address in ('http://example.com', 'http://example.com/x'):
            self.assertRefused(address, snapshot, PUBLIC, reason='excluded')

    def test_a_path_counts_only_inside_its_target(self):
        other = spec('domain', 'example.org')
        self.assertAllowed('http://example.com/a', scope(SITE, exclusions=[('path', '/a', other)]), PUBLIC)
        for owner in (spec('domain', 'example.com'), spec('cidr', '8.8.8.0/24')):
            self.assertRefused('http://example.com/a', scope(SITE, exclusions=[('path', '/a', owner)]), PUBLIC)


class UrlTests(ScopeTestCase):
    def test_redirects(self):
        """A redirect is checked like any other address."""
        for address in [
            'http://example.org/',
            'http://169.254.169.254/latest/meta-data',
            'http://10.0.0.7/',
            'file:///etc/passwd',
            'ftp://example.com/',
            'gopher://example.com/',
            'javascript:alert(1)',
            '//example.com/',
            '/relative',
            '',
            ' ',
        ]:
            with self.subTest(address=address):
                self.assertRefused(address, scope(SITE), PUBLIC)

    def test_addresses_that_programs_read_in_different_ways(self):
        for address in [
            'http://example.com@evil.test/',
            'http://evil.test@example.com/',
            'http://user:pw@example.com/',
            'http://@example.com/',
            'http://example.com\\@evil.test/',
            'http://evil.test\\.example.com/',
            'http://example.com\t.evil.test/',
            'http://exam\nple.com/',
            ' http://example.com/',
            'http://example.com/a b',
            'http://example.com\x00/',
            'http:example.com',
            'http:/example.com',
            'http:///example.com',
            'http://example.com:99999/',
            'http://example.com:0/',
            'http://example.com:x/',
            'http://[example.com/',
            'http://[example.com]/',
            'http://exa%6dple.com/',
            'http://example.com,evil.test/',
            'http://-example.com/',
            '--example.com',
        ]:
            with self.subTest(address=address):
                self.assertRefused(address, scope(WIDE_SITE), PUBLIC)
