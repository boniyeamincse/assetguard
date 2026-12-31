from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Notification


class NotificationActionTests(TestCase):
    def test_only_post_with_csrf_changes_own_notifications(self):
        user, other = (get_user_model().objects.create_user(name, f'{name}@example.com') for name in ('a', 'b'))
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(user)
        foreign = Notification.objects.create(recipient=other)
        for name in ('mark_read', 'mark_all_read', 'delete'):
            with self.subTest(action=name):
                notice = Notification.objects.create(recipient=user)
                url = reverse(f'notifications:{name}', args=[] if name == 'mark_all_read' else [notice.pk])
                self.client.get(reverse('notifications:notification_list'))
                self.assertEqual(self.client.get(url).status_code, 405)
                self.assertEqual(self.client.post(url).status_code, 403)
                notice.refresh_from_db()
                self.assertFalse(notice.is_read or notice.is_deleted)
                for _ in range(2):
                    response = self.client.post(url, HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
                    self.assertEqual(response.status_code, 302)
                notice.refresh_from_db()
                self.assertEqual(notice.is_deleted, name == 'delete')
                self.assertEqual(notice.read_at is not None, name != 'delete')
                foreign.refresh_from_db()
                self.assertFalse(foreign.is_read or foreign.is_deleted)
