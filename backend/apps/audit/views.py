from django.views.generic import ListView

from core.pagination import LOG_PAGE_SIZE
from core.permissions.views import PermissionMixin

from .forms import AuditFilterForm
from .models import AuditLog
from .selectors import search_log


class AuditLogListView(PermissionMixin, ListView):
    permission = 'audit.view'
    model = AuditLog
    template_name = 'audit/audit_logs.html'
    context_object_name = 'logs'
    paginate_by = LOG_PAGE_SIZE

    def get_queryset(self):
        self.form = AuditFilterForm(self.request.GET)
        return search_log(**self.form.cleaned_data) if self.form.is_valid() else AuditLog.objects.none()

    def get_context_data(self, **kwargs):
        filters = self.request.GET.copy()
        filters.pop('page', None)
        return super().get_context_data(form=self.form, filters=filters.urlencode(), **kwargs)
