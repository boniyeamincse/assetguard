from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import AuditLog

class AuditLogListView(LoginRequiredMixin, ListView):
    model = AuditLog
    template_name = 'audit/audit_logs.html'
    context_object_name = 'logs'
    paginate_by = 50

    def get_queryset(self):
        if not self.request.user.is_super_admin():
            from django.http import HttpResponseForbidden
            raise HttpResponseForbidden()
        
        queryset = AuditLog.objects.all().order_by('-created_at')
        
        search = self.request.GET.get('search', '')
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(action__icontains=search) | 
                Q(user__username__icontains=search) |
                Q(module_name__icontains=search)
            )
            
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['current_search'] = self.request.GET.get('search', '')
        return context
