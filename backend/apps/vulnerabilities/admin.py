from django.contrib import admin

from core.permissions import can

from .models import RetestResult, Vulnerability, VulnerabilityComment, VulnerabilityEvidence, VulnerabilityStatusHistory
from .services.deadlines import apply_severity_change


@admin.register(Vulnerability)
class VulnerabilityAdmin(admin.ModelAdmin):
    list_display = ('vulnerability_code', 'title', 'asset', 'severity', 'status', 'assigned_to', 'created_at')

    list_filter = ('severity', 'priority', 'status', 'bug_type', 'created_at')
    search_fields = ('vulnerability_code', 'title', 'description')
    readonly_fields = ('due_date', 'status', 'fixed_at', 'closed_at', 'vulnerability_code', 'created_at', 'updated_at')
    fieldsets = (
        ('Identification', {'fields': ('vulnerability_code', 'title', 'asset', 'description')}),
        ('Classification', {'fields': ('bug_type', 'severity', 'priority')}),
        (
            'Details',
            {
                'fields': (
                    'cvss_score',
                    'affected_url',
                    'affected_parameter',
                    'steps_to_reproduce',
                    'impact',
                    'recommendation',
                )
            },
        ),
        ('Assignment', {'fields': ('reported_by', 'assigned_to')}),
        ('Status & Dates', {'fields': ('status', 'due_date', 'fixed_at', 'closed_at')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )

    def save_model(self, request, obj, form, change):
        if change and 'severity' in form.changed_data:
            before = self.get_queryset(request).get(pk=obj.pk)
            apply_severity_change(before, obj)
        super().save_model(request, obj, form, change)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        # Django admin saves the whole model inside its change-form transaction.
        if request.method == 'POST' and request.resolver_match.url_name == 'vulnerabilities_vulnerability_change':
            return queryset.select_for_update(of=('self',))
        return queryset


@admin.register(VulnerabilityComment)
class VulnerabilityCommentAdmin(admin.ModelAdmin):
    list_display = ('vulnerability', 'user', 'created_at')
    list_filter = ('created_at', 'user')
    search_fields = ('vulnerability__vulnerability_code', 'comment')


@admin.register(VulnerabilityEvidence)
class VulnerabilityEvidenceAdmin(admin.ModelAdmin):
    """Only metadata here. File operations must use the audited evidence views."""

    list_display = ('vulnerability', 'file_name', 'file_type', 'uploaded_by', 'created_at')
    fields = (*list_display, 'file_size')
    search_fields = ('vulnerability__vulnerability_code', 'file_name')

    def get_queryset(self, request):
        visible = Vulnerability.objects.allowed(request.user, 'vulnerabilities.view_evidence')
        return super().get_queryset(request).filter(vulnerability__in=visible)

    def has_view_permission(self, request, obj=None):
        item = obj.vulnerability if obj else None
        return super().has_view_permission(request, obj) and can(request.user, 'vulnerabilities.view_evidence', item)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(VulnerabilityStatusHistory)
class VulnerabilityStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ('vulnerability', 'old_status', 'new_status', 'changed_by', 'created_at')
    list_filter = ('new_status', 'created_at')
    search_fields = ('vulnerability__vulnerability_code',)


@admin.register(RetestResult)
class RetestResultAdmin(admin.ModelAdmin):
    list_display = ('vulnerability', 'result', 'retested_by', 'retest_date')
    list_filter = ('result', 'retest_date')
    search_fields = ('vulnerability__vulnerability_code',)
