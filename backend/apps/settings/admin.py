from django.contrib import admin
from django.shortcuts import redirect

from core.permissions import require

from .models import SystemSetting


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    """Use the same validated, audited editor from both interfaces."""

    actions = None
    list_display = ('key', 'value', 'setting_type', 'updated_at')

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        require(request.user, 'settings.manage')
        return redirect('settings:general_settings')

    def delete_view(self, request, object_id, extra_context=None):
        require(request.user, 'settings.manage')
        return redirect('settings:general_settings')
