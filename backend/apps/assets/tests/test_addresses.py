from datetime import timedelta
from threading import Barrier, Thread
from time import sleep

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.assets.models import Address, Asset, Service
from apps.assets.services import (
    ServiceSeen,
    delete_asset,
    merge_assets,
    record_closed_ports,
    record_observation,
    retire_asset,
)
from apps.audit.models import AuditLog
from apps.vulnerabilities.models import Vulnerability, VulnerabilityStatusHistory

User = get_user_model()
NOW = timezone.now()
EARLIER = NOW - timedelta(days=1)


def problem(asset, **values):
    return Vulnerability.objects.create(
        asset=asset, title='t', description='d', bug_type='xss', severity='high', **values
    )


class ObservationTests(TestCase):
    def test_the_same_observation_twice_changes_only_times(self):
        web = ServiceSeen(443, name='https', product='nginx', version='1.27')
        first = record_observation(host='10.0.0.5', services=[web], at=EARLIER)
        second = record_observation(host='10.0.0.5', services=[web], at=NOW)
        self.assertEqual(first, second)
        self.assertEqual((second.origin, second.asset_name), ('discovered', '10.0.0.5'))
        self.assertEqual((second.first_seen, second.last_seen), (EARLIER, NOW))
        for item in (Address.objects.get(), Service.objects.get()):
            self.assertEqual((item.first_seen, item.last_seen), (EARLIER, NOW))
        self.assertEqual(AuditLog.objects.filter(action='asset.created', user=None).count(), 1)

    def test_late_results_do_not_move_time_back_or_replace_newer_details(self):
        record_observation(host='10.0.0.5', services=[ServiceSeen(80, product='new')], at=NOW)
        asset = record_observation(host='10.0.0.5', services=[ServiceSeen(80, product='old')], at=EARLIER)
        service = Service.objects.get()
        self.assertEqual((service.product, service.first_seen, service.last_seen), ('new', EARLIER, NOW))
        self.assertEqual((asset.first_seen, asset.last_seen), (EARLIER, NOW))

    def test_a_scan_that_learns_less_keeps_what_is_known(self):
        record_observation(host='10.0.0.5', services=[ServiceSeen(80, product='nginx')], at=EARLIER)
        record_observation(host='10.0.0.5', services=[ServiceSeen(80)], at=NOW)
        self.assertEqual(Service.objects.get().product, 'nginx')

    def test_another_product_does_not_keep_the_old_version(self):
        for product, version in (('nginx', '1.27'), ('Apache', '')):
            record_observation(host='10.0.0.5', services=[ServiceSeen(80, product=product, version=version)])
        self.assertEqual((Service.objects.get().product, Service.objects.get().version), ('Apache', ''))

    def test_different_spellings_are_one_asset(self):
        hosts = ('Example.COM.', 'example.com', '2001:DB8::1', '2001:db8:0:0:0:0:0:1')
        self.assertEqual(len({record_observation(host=host).pk for host in hosts}), 2)

    def test_websites_on_one_address_stay_separate(self):
        assets = {
            record_observation(host=host, addresses=['10.0.0.5']).pk
            for host in ('a.example.com', 'b.example.com', '10.0.0.5')
        }
        self.assertEqual(len(assets), 3)

    def test_addresses_a_name_no_longer_has_become_history(self):
        record_observation(host='a.example.com', addresses=['10.0.0.5'], at=EARLIER)
        asset = record_observation(host='a.example.com', addresses=['10.0.0.6'], at=NOW)
        current = dict(asset.addresses.values_list('value', 'is_current'))
        self.assertEqual(current, {'a.example.com': True, '10.0.0.5': False, '10.0.0.6': True})
        record_observation(host='a.example.com', at=NOW + timedelta(hours=1))
        self.assertTrue(asset.addresses.get(value='10.0.0.6').is_current)  # unknown is not the same as none

    def test_hostile_text_is_cleaned_and_cut(self):
        bad = 'a\x00\x1b\n' + 'b' * 500
        details = {'product': bad, 'technologies': [bad] * 60, 'certificate': {'names': [bad]}}
        record_observation(host='10.0.0.5', services=[ServiceSeen(80, **details)])
        service = Service.objects.get()
        self.assertEqual(service.product, 'a' + 'b' * 199)
        self.assertEqual((len(service.technologies), service.technologies[0]), (50, 'a' + 'b' * 99))
        self.assertNotIn('\x00', service.certificate['names'][0])

    def test_only_one_host_is_accepted(self):
        for host in ('10.0.0.0/24', 'not a host', ''):
            with self.subTest(host=host), self.assertRaises((ValueError, ValidationError)):
                record_observation(host=host)
        self.assertFalse(Asset.objects.exists())

    def test_only_a_refusal_closes_a_service(self):
        record_observation(host='10.0.0.5', services=[ServiceSeen(80), ServiceSeen(443)], at=EARLIER)
        record_observation(host='a.example.com', addresses=['10.0.0.5'], services=[ServiceSeen(80, address='10.0.0.5')])
        seen = {'host': '10.0.0.5', 'address': '10.0.0.5', 'ports': {80, 81}}
        record_closed_ports(**seen, at=EARLIER)  # not newer than the sighting
        self.assertEqual(Service.objects.filter(is_open=False).count(), 0)
        record_closed_ports(**seen, at=NOW)
        self.assertEqual(Service.objects.get(is_open=False).port, 80)
        self.assertEqual(Address.objects.filter(services__is_open=True).count(), 2)
        record_observation(host='10.0.0.5', services=[ServiceSeen(80)], at=NOW)
        self.assertFalse(Service.objects.filter(is_open=False).exists())

    def test_a_retired_asset_stays_retired(self):
        asset = record_observation(host='10.0.0.5', at=EARLIER)
        Asset.objects.update(status='retired')
        record_observation(host='10.0.0.5', at=NOW)
        asset.refresh_from_db()
        self.assertEqual((asset.status, asset.last_seen), ('retired', NOW))


class ParallelObservationTests(TransactionTestCase):
    serialized_rollback = True

    def test_ten_at_once_create_one_asset(self):
        barrier, failures = Barrier(10, timeout=10), []

        def observe():
            try:
                barrier.wait()
                record_observation(host='10.0.0.5', services=[ServiceSeen(443)])
            except Exception as error:
                failures.append(error)
            finally:
                connection.close()

        threads = [Thread(target=observe) for _ in range(10)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        self.assertEqual(failures, [])
        self.assertEqual([model.objects.count() for model in (Asset, Address, Service)], [1, 1, 1])

    def test_a_scan_that_waited_for_a_merge_updates_the_target(self):
        admin = User.objects.create_superuser('admin', 'admin@example.com', 'x')
        source, target = record_observation(host='10.0.0.5'), record_observation(host='a.example.com')
        found = []

        def observe():
            try:
                found.append(record_observation(host='10.0.0.5'))
            finally:
                connection.close()

        with transaction.atomic():
            merge_assets(actor=admin, source_id=source.pk, target_id=target.pk)
            thread = Thread(target=observe)
            thread.start()
            self.wait_for_a_blocked_query()
        thread.join(10)
        self.assertEqual(found, [target])
        self.assertFalse(source.addresses.exists())

    def wait_for_a_blocked_query(self):
        for _ in range(100):
            with connection.cursor() as cursor:
                cursor.execute(
                    'SELECT count(*) FROM pg_locks WHERE NOT granted AND pid IN '
                    '(SELECT pid FROM pg_stat_activity WHERE datname = current_database())'
                )
                if cursor.fetchone()[0]:
                    return
            sleep(0.05)
        self.fail('The scan did not wait for the merge')


class TypedAddressTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('admin', 'admin@example.com', 'x')

    def save(self, asset=None, **changes):
        self.client.force_login(self.admin)
        data = {'asset_name': 'a', 'asset_type': 'api', 'criticality': 'low', 'status': 'active', **changes}
        url = reverse('assets:asset_edit', args=[asset.pk]) if asset else reverse('assets:asset_create')
        self.assertEqual(self.client.post(url, data).status_code, 302)
        return asset or Asset.objects.latest('pk')

    def addresses(self, asset):
        return {a.value: (a.is_current, a.identifies) for a in asset.addresses.all()}

    def test_a_scan_updates_the_asset_a_person_added(self):
        asset = self.save(domain='Shop.example.com', server_ip='10.0.0.5')
        self.assertEqual(self.addresses(asset), {'shop.example.com': (True, True), '10.0.0.5': (True, False)})
        self.assertEqual(record_observation(host='shop.example.com'), asset)
        self.assertNotEqual(record_observation(host='10.0.0.5'), asset)

    def test_a_changed_address_becomes_history(self):
        asset = self.save(server_ip='10.0.0.5')
        self.save(asset, server_ip='10.0.0.6')
        self.assertEqual(self.addresses(asset), {'10.0.0.5': (False, False), '10.0.0.6': (True, True)})

    def test_text_that_is_not_an_address_is_accepted_but_not_recorded(self):
        self.assertEqual(self.addresses(self.save(server_ip='behind the proxy')), {})

    def test_the_first_asset_keeps_a_shared_address(self):
        first, second = self.save(server_ip='10.0.0.5'), self.save(server_ip='10.0.0.5')
        self.assertEqual(self.addresses(second), {'10.0.0.5': (True, False)})
        self.assertEqual(record_observation(host='10.0.0.5'), first)


class MergeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('admin', 'admin@example.com', 'x')

    def setUp(self):
        self.source = record_observation(
            host='10.0.0.5', services=[ServiceSeen(80, product='new'), ServiceSeen(22)], at=NOW
        )
        old = ServiceSeen(80, product='old', address='10.0.0.5')
        self.target = record_observation(host='a.example.com', addresses=['10.0.0.5'], services=[old], at=EARLIER)

    def merge(self, actor=None):
        return merge_assets(actor=actor or self.admin, source_id=self.source.pk, target_id=self.target.pk)

    def test_vulnerabilities_and_history_are_kept(self):
        items = [problem(self.source), problem(self.source, status='closed'), problem(self.target)]
        entry = VulnerabilityStatusHistory.objects.create(vulnerability=items[0], old_status='', new_status='new')
        updated = items[0].updated_at
        self.merge()
        self.assertCountEqual(self.target.vulnerabilities.all(), items)
        items[0].refresh_from_db()
        self.assertEqual((items[0].status_history.get(), items[0].updated_at), (entry, updated))

    def test_addresses_and_services_are_joined(self):
        target = self.merge()
        self.assertEqual((target.first_seen, target.last_seen), (EARLIER, NOW))
        self.assertFalse(self.source.addresses.exists())
        address = target.addresses.get(value='10.0.0.5')
        self.assertEqual((address.first_seen, address.last_seen), (EARLIER, NOW))
        self.assertEqual(list(address.services.values_list('port', 'product')), [(22, ''), (80, 'new')])

    def test_the_next_scan_does_not_create_the_source_again(self):
        self.merge()
        self.assertEqual(record_observation(host='10.0.0.5'), self.target)
        self.assertEqual(Asset.objects.count(), 2)

    def test_source_is_retired_and_logged(self):
        self.merge()
        self.source.refresh_from_db()
        self.assertEqual((self.source.status, self.source.merged_into), ('retired', self.target))
        self.assertEqual(AuditLog.objects.get(action='asset.merged').new_value['merged_into'], self.target.asset_code)

    def test_impossible_merges_are_refused(self):
        with self.assertRaises(ValidationError):
            merge_assets(actor=self.admin, source_id=self.source.pk, target_id=self.source.pk)
        self.merge()
        with self.assertRaises(ValidationError):
            self.merge()
        with self.assertRaises(ValidationError):  # the source is retired now
            merge_assets(actor=self.admin, source_id=self.target.pk, target_id=self.source.pk)

    def test_permission_for_both_assets_is_needed(self):
        security = User.objects.create_user('security', 'security@example.com', 'x', role_id='security_team')
        with self.assertRaises(PermissionDenied):
            self.merge(security)
        role = Role.objects.create(code='own', name='own', scope='own', permissions=['assets.view', 'assets.edit'])
        with self.assertRaises(Asset.DoesNotExist):
            self.merge(User.objects.create_user('own', 'own@example.com', 'x', role=role))


class MergePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('admin', 'admin@example.com', 'x')
        cls.source, cls.target, cls.retired = (
            Asset.objects.create(asset_name=name, asset_type='api', status=status)
            for name, status in (('source', 'active'), ('target', 'active'), ('old', 'retired'))
        )
        cls.item = problem(cls.source)
        cls.url = reverse('assets:asset_merge', args=[cls.source.pk])

    def test_merges_and_opens_the_kept_asset(self):
        self.client.force_login(self.admin)
        response = self.client.post(self.url, {'target': self.target.pk, 'confirm': 'on'})
        self.assertRedirects(response, reverse('assets:asset_detail', args=[self.target.pk]))
        self.item.refresh_from_db()
        self.assertEqual(self.item.asset, self.target)
        self.assertEqual(self.client.get(self.url).status_code, 404)  # it cannot be merged twice

    def test_wrong_choices_change_nothing(self):
        self.client.force_login(self.admin)
        for data in (
            {'target': self.target.pk},
            {'target': self.source.pk, 'confirm': 'on'},
            {'target': self.retired.pk, 'confirm': 'on'},
            {'confirm': 'on'},
        ):
            with self.subTest(data=data):
                self.assertEqual(self.client.post(self.url, data).status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.asset, self.source)

    def test_only_people_who_may_retire_can_open_it(self):
        security = User.objects.create_user('security', 'security@example.com', 'x', role_id='security_team')
        detail = reverse('assets:asset_detail', args=[self.source.pk])
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(detail), self.url)
        self.client.force_login(security)
        self.assertNotContains(self.client.get(detail), self.url)
        self.assertEqual(self.client.post(self.url, {'target': self.target.pk, 'confirm': 'on'}).status_code, 403)


class RetireTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('admin', 'admin@example.com', 'x')
        cls.security = User.objects.create_user('security', 'security@example.com', 'x', role_id='security_team')
        cls.asset = Asset.objects.create(asset_name='a', asset_type='api')

    def url(self, name):
        return reverse(f'assets:{name}', args=[self.asset.pk])

    def test_an_asset_with_vulnerabilities_cannot_be_deleted(self):
        problem(self.asset)
        with self.assertRaises(ValidationError):
            delete_asset(self.admin, self.asset.pk)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(self.url('asset_delete')), self.url('asset_delete'))
        page = self.client.get(self.url('asset_delete'))
        self.assertContains(page, f'action="{self.url("asset_retire")}"')
        self.assertTrue(Asset.objects.exists())

    def test_retiring_keeps_everything(self):
        item = problem(self.asset)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(self.url('asset_retire')), self.url('asset_detail'))
        self.asset.refresh_from_db()
        self.assertEqual(self.asset.status, 'retired')
        self.assertTrue(Vulnerability.objects.filter(pk=item.pk).exists())
        retire_asset(self.admin, self.asset.pk)
        self.assertEqual(AuditLog.objects.filter(action='asset.retired').count(), 1)

    def test_retiring_needs_permission_and_post(self):
        self.client.force_login(self.security)
        self.assertEqual(self.client.post(self.url('asset_retire')).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url('asset_retire')).status_code, 405)
        with self.assertRaises(PermissionDenied):
            retire_asset(self.security, self.asset.pk)


class DetailPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('admin', 'admin@example.com', 'x')

    def page(self, person, asset):
        self.client.force_login(person)
        return self.client.get(reverse('assets:asset_detail', args=[asset.pk]))

    def test_addresses_and_services_are_shown_and_escaped(self):
        page = self.page(
            self.admin, record_observation(host='10.0.0.5', services=[ServiceSeen(443, product='<script>x')])
        )
        self.assertContains(page, '443/tcp')
        self.assertContains(page, '&lt;script&gt;x')

    def test_merge_target_is_named_only_to_people_who_may_see_it(self):
        role = Role.objects.create(code='own', name='own', scope='own', permissions=['assets.view'])
        owner = User.objects.create_user('own', 'own@example.com', 'x', role=role)
        target = Asset.objects.create(asset_name='b', asset_type='api')
        source = Asset.objects.create(asset_name='a', asset_type='api', project_owner=owner, merged_into=target)
        self.assertContains(self.page(self.admin, source), target.asset_code)
        page = self.page(owner, source)
        self.assertContains(page, 'merged into another asset')
        self.assertNotContains(page, target.asset_code)


class CopyMigrationTests(TransactionTestCase):
    serialized_rollback = True

    def test_present_assets_get_their_addresses(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        before = [('assets', '0002_asset_domain_asset_request_id')]
        executor.migrate(before)
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        old = executor.loader.project_state(before).apps.get_model('assets', 'Asset')
        rows = [('Shop.example.com', '10.0.0.5'), ('', '10.0.0.5'), ('', '10.0.0.5'), ('', 'rack 4'), ('', '')]
        for number, (domain, server_ip) in enumerate(rows):
            old.objects.create(asset_code=f'A{number}', asset_name='a', domain=domain, server_ip=server_ip)
        MigrationExecutor(connection).migrate(latest)
        self.assertCountEqual(
            Address.objects.values_list('asset__asset_code', 'kind', 'value', 'identifies'),
            [
                ('A0', 'hostname', 'shop.example.com', True),
                ('A0', 'ip', '10.0.0.5', False),
                ('A1', 'ip', '10.0.0.5', True),
                ('A2', 'ip', '10.0.0.5', False),
            ],
        )
        self.assertEqual(Asset.objects.filter(origin='manual', last_seen=None).count(), 5)
