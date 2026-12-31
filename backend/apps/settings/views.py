import sys
from datetime import timedelta

import psutil
from django import get_version as django_version
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.utils import timezone

from core.permissions.views import permission_required

from .models import SystemSetting
from .services import save_settings

User = get_user_model()


@permission_required('settings.manage')
def settings_index(request):
    """Settings main page"""
    return redirect('settings:general_settings')


@permission_required('settings.manage')
def platform_settings(request):
    """Platform overview and environment settings"""
    if request.method == 'POST':
        app_name = request.POST.get('app_name', settings.PRODUCT_NAME)
        app_version = request.POST.get('app_version', '2.0')
        organization = request.POST.get('organization', '')
        support_email = request.POST.get('support_email', '')

        save_settings(
            request.user,
            app_name=app_name,
            app_version=app_version,
            organization=organization,
            support_email=support_email,
        )

        messages.success(request, 'Platform settings updated successfully!')
        return redirect('settings:platform_settings')

    settings_dict = {s.key: s.value for s in SystemSetting.objects.all()}

    context = {
        'platform_name': settings_dict.get('app_name', settings.PRODUCT_NAME),
        'platform_version': settings_dict.get('app_version', '2.0'),
        'organization': settings_dict.get('organization', ''),
        'support_email': settings_dict.get('support_email', ''),
        'current_user': request.user,
        'django_version': django_version(),
        'python_version': sys.version.split()[0],
    }

    return render(request, 'settings/platform_settings.html', context)


@permission_required('settings.manage')
def general_settings(request):
    """General system settings"""
    if request.method == 'POST':
        app_name = request.POST.get('app_name', settings.PRODUCT_NAME)
        app_version = request.POST.get('app_version', '2.0')
        organization = request.POST.get('organization', '')
        support_email = request.POST.get('support_email', '')

        save_settings(
            request.user,
            app_name=app_name,
            app_version=app_version,
            organization=organization,
            support_email=support_email,
        )

        messages.success(request, 'Settings updated successfully!')
        return redirect('settings:general_settings')

    settings_dict = {s.key: s.value for s in SystemSetting.objects.all()}

    context = {
        'app_name': settings_dict.get('app_name', settings.PRODUCT_NAME),
        'app_version': settings_dict.get('app_version', '2.0'),
        'organization': settings_dict.get('organization', ''),
        'support_email': settings_dict.get('support_email', ''),
        'current_user': request.user,
    }

    return render(request, 'settings/general_settings.html', context)


@permission_required('settings.manage')
def server_monitor(request):
    """Server monitoring page"""
    settings_dict = {s.key: s.value for s in SystemSetting.objects.all()}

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
        'python_version': __import__('sys').version.split()[0],
        'server_uptime': timezone.now(),
        'app_name': settings_dict.get('app_name', settings.PRODUCT_NAME),
        'app_version': settings_dict.get('app_version', '2.0'),
        'organization': settings_dict.get('organization', ''),
    }

    return render(request, 'settings/server_monitor.html', context)


@permission_required('settings.manage')
def notification_settings(request):
    """Notification settings"""
    if request.method == 'POST':
        enable_email = request.POST.get('enable_email') == 'on'
        enable_system = request.POST.get('enable_system') == 'on'
        critical_threshold = request.POST.get('critical_threshold', '7')

        save_settings(
            request.user,
            enable_email_notifications=enable_email,
            enable_system_notifications=enable_system,
            critical_bug_threshold_days=critical_threshold,
        )

        messages.success(request, 'Notification settings updated!')
        return redirect('settings:notification_settings')

    settings_dict = {s.key: s.value for s in SystemSetting.objects.all()}

    context = {
        'enable_email': settings_dict.get('enable_email_notifications', 'True') == 'True',
        'enable_system': settings_dict.get('enable_system_notifications', 'True') == 'True',
        'critical_threshold': settings_dict.get('critical_bug_threshold_days', '7'),
    }

    return render(request, 'settings/notification_settings.html', context)


@permission_required('settings.manage')
def security_settings(request):
    """Security and access control settings"""
    if request.method == 'POST':
        session_timeout = request.POST.get('session_timeout', '3600')
        force_https = request.POST.get('force_https') == 'on'
        allow_registration = request.POST.get('allow_registration') == 'on'

        save_settings(
            request.user,
            session_timeout_seconds=session_timeout,
            force_https=force_https,
            allow_user_registration=allow_registration,
        )

        messages.success(request, 'Security settings updated!')
        return redirect('settings:security_settings')

    settings_dict = {s.key: s.value for s in SystemSetting.objects.all()}

    context = {
        'session_timeout': settings_dict.get('session_timeout_seconds', '3600'),
        'force_https': settings_dict.get('force_https', 'False') == 'True',
        'allow_registration': settings_dict.get('allow_user_registration', 'False') == 'True',
    }

    return render(request, 'settings/security_settings.html', context)
