from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import services
from .models import Notification


@login_required
def notification_list(request):
    """List all notifications for current user (excluding deleted)"""
    notifications = Notification.objects.filter(recipient=request.user, is_deleted=False)
    unread_count = notifications.filter(is_read=False).count()

    context = {
        'notifications': notifications,
        'unread_count': unread_count,
    }
    return render(request, 'notifications/list.html', context)


def _success(request):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'success'})
    return redirect('notifications:notification_list')


@login_required
@require_POST
def mark_notification_read(request, pk):
    services.mark_read(request.user, pk)
    return _success(request)


@login_required
@require_POST
def mark_all_notifications_read(request):
    services.mark_all_read(request.user)
    return _success(request)


@login_required
@require_POST
def delete_notification(request, pk):
    services.delete_notification(request.user, pk)
    return _success(request)
