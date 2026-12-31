from django.test import TestCase

from apps.accounts.models import User


class UserAdminRoleTests(TestCase):
    def test_superuser_without_super_admin_role_is_treated_as_super_admin(self):
        user = User.objects.create(username='superuser', is_superuser=True, is_staff=True)
        user.set_password('testpass123')
        user.save()

        self.assertTrue(user.is_super_admin())
