from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.targets import services
from apps.targets.models import Target

from .test_services import TargetTestCase


class PageTests(TargetTestCase):
    def post(self, name, *args, **data):
        return self.client.post(reverse(f'targets:{name}', args=args), data)

    def page(self, target):
        return self.client.get(reverse('targets:target_detail', args=[target.pk]))

    def test_add_and_edit(self):
        self.client.force_login(self.karim)
        data = {'address': 'Example.com', 'permission_note': 'Ours', 'max_requests_per_second': 10}
        response = self.post('target_create', **data)
        target = Target.objects.get()
        self.assertRedirects(response, reverse('targets:target_detail', args=[target.pk]))
        self.assertEqual((target.value, target.created_by), ('example.com', self.karim))
        response = self.post('target_create', **data)
        self.assertContains(response, 'already in the list')
        response = self.post('target_edit', target.pk, **data | {'address': '10.0.0.0/8'})
        self.assertContains(response, 'too large')
        self.post('target_edit', target.pk, **data | {'include_subdomains': 'on'})
        self.assertTrue(self.fresh(target).include_subdomains)

    def test_each_person_sees_only_the_actions_they_may_use(self):
        target = self.add()
        approve, reject, edit = (
            reverse(f'targets:{name}', args=[target.pk]) for name in ('target_approve', 'target_reject', 'target_edit')
        )
        for person, shown, hidden in [
            (self.root, [approve, reject, edit], []),
            (self.karim, [edit], [approve, reject]),
        ]:
            self.client.force_login(person)
            page = self.page(target)
            for address in shown:
                self.assertContains(page, address)
            for address in hidden:
                self.assertNotContains(page, address)
        self.client.force_login(self.rina)
        self.assertEqual(self.page(target).status_code, 403)

    def test_approve_after_a_change_in_the_meantime(self):
        target = self.add()
        seen = target.version
        self.edit(target, address='10.0.0.0/23')
        self.client.force_login(self.root)
        response = self.post('target_approve', target.pk, seen=seen)
        self.assertContains(response, 'changed after you opened it', status_code=422)
        self.assertContains(response, f'value="{self.fresh(target).version}"', status_code=422)
        self.post('target_approve', target.pk, seen=self.fresh(target).version)
        self.assertTrue(self.fresh(target).is_approved)

    def test_own_target_asks_for_confirmation(self):
        target = self.add(actor=self.root)
        self.client.force_login(self.root)
        self.assertContains(self.page(target), 'You asked for this approval yourself')
        response = self.post('target_approve', target.pk, seen=target.version)
        self.assertContains(response, 'Confirm in writing', status_code=422)

    def test_withdraw_and_ask_again(self):
        target = self.approve(self.add())
        self.client.force_login(self.root)
        self.assertEqual(self.post('target_revoke', target.pk).status_code, 422)
        self.post('target_revoke', target.pk, note='Sold')
        self.assertContains(self.page(target), 'Withdrawn')
        self.post('target_request_approval', target.pk)
        self.assertEqual(self.fresh(target).approval_status, 'pending')

    def test_exclusion_of_another_target_is_not_found(self):
        target, other = self.add(), self.add('10.1.0.0/24')
        exclusion = services.add_exclusion(actor=self.karim, target_id=other.pk, address='10.1.0.1', reason='x')
        self.client.force_login(self.karim)
        self.assertEqual(self.post('exclusion_remove', target.pk, exclusion.pk).status_code, 404)
        self.assertTrue(other.exclusions.exists())

    def test_import_shows_problems(self):
        self.client.force_login(self.karim)
        wrong = SimpleUploadedFile('t.csv', b'address,reason\n<b>x</b>,y')
        response = self.post('target_import', file=wrong)
        self.assertContains(response, 'Nothing was imported')
        self.assertNotContains(response, '<b>x</b>')
        self.post('target_import', file=SimpleUploadedFile('t.csv', b'address,reason\n10.0.0.1,y'))
        self.assertEqual(Target.objects.count(), 1)

    def test_list_filters_and_query_count(self):
        self.client.force_login(self.root)
        url = reverse('targets:target_list')
        self.add()
        few = self.count(url)
        for number in range(10):
            self.approve(self.add(f'10.2.0.{number + 1}'))
        self.assertEqual(self.count(url), few)
        for query, total in [('?status=pending', 1), ('?status=approved', 10), ('?search=10.2', 10), ('?status=x', 11)]:
            self.assertEqual(self.client.get(url + query).context['paginator'].count, total)

    def count(self, url):
        with CaptureQueriesContext(connection) as calls:
            self.client.get(url)
        return len(calls)
