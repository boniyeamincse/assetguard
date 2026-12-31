from django.contrib.auth.mixins import UserPassesTestMixin
from django.shortcuts import redirect


class SuperAdminRequiredMixin(UserPassesTestMixin):
    """Allow super admins only. Combine with LoginRequiredMixin, listed first."""

    def test_func(self):
        return self.request.user.is_super_admin()

    def handle_no_permission(self):
        return redirect('dashboard:dashboard')
