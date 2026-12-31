import sys
from dataclasses import asdict
from datetime import timedelta

import psutil
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.utils import timezone

from core.permissions.views import permission_required

from .forms import SettingsForm
from .services import save_settings

User = get_user_model()


@permission_required('settings.manage')
def settings_index(request):
    """Settings main page"""
    return redirect('settings:general_settings')


@permission_required('settings.manage')
def general_settings(request):
    initial = asdict(request.site)
    if request.method == 'POST':
        changes = {key: request.POST[key] for key in initial if key in request.POST}
        form = SettingsForm({**initial, **changes})
        if form.is_valid() and changes:
            save_settings(request.user, **{key: form.cleaned_data[key] for key in changes})
            messages.success(request, 'Settings saved.')
            return redirect('settings:general_settings')
        if not changes:
            form.add_error(None, 'No supported settings were submitted.')
    else:
        form = SettingsForm(initial=initial)
    return render(request, 'settings/general_settings.html', {'form': form}, status=422 if form.errors else 200)


@permission_required('settings.manage')
def server_monitor(request):
    """Server monitoring page"""

    # Get system information
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')

    # Database statistics
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    last_hour_logins = User.objects.filter(last_login__gte=timezone.now() - timedelta(hours=1)).count()

    context = {
        'cpu_percent': cpu_percent,
        'memory_percent': memory.percent,
        'memory_available_gb': memory.available / (1024**3),
        'memory_total_gb': memory.total / (1024**3),
        'disk_percent': disk.percent,
        'disk_free_gb': disk.free / (1024**3),
        'disk_total_gb': disk.total / (1024**3),
        'total_users': total_users,
        'active_users': active_users,
        'last_hour_logins': last_hour_logins,
        'python_version': sys.version.split()[0],
        'server_uptime': timezone.now(),
        'app_name': request.site.app_name,
        'app_version': request.site.app_version,
        'organization': request.site.organization,
    }

    return render(request, 'settings/server_monitor.html', context)
