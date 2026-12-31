from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.accounts.selectors.users import active_super_admins, active_users_with

from .models import Notification


def mark_read(recipient, pk):
    get_object_or_404(Notification, pk=pk, recipient=recipient, is_deleted=False).mark_as_read()


def mark_all_read(recipient):
    Notification.objects.filter(recipient=recipient, is_read=False, is_deleted=False).update(
        is_read=True, read_at=timezone.now()
    )


def delete_notification(recipient, pk):
    get_object_or_404(Notification, pk=pk, recipient=recipient).soft_delete()


def create_notification(
    recipient,
    notification_type,
    title,
    message,
    sender=None,
    priority='info',
    related_asset=None,
    related_vulnerability=None,
    action_url=None,
):
    """Create a new notification"""
    return Notification.objects.create(
        recipient=recipient,
        sender=sender,
        notification_type=notification_type,
        priority=priority,
        title=title,
        message=message,
        related_asset=related_asset,
        related_vulnerability=related_vulnerability,
        action_url=action_url,
    )


def notify_bug_assigned(vulnerability, assigned_to, sender):
    """Notify user when bug is assigned"""
    title = f'Bug Assigned: {vulnerability.vulnerability_code}'
    message = f'You have been assigned to bug {vulnerability.vulnerability_code}: {vulnerability.title}'
    action_url = f'/vulnerabilities/{vulnerability.pk}/'

    create_notification(
        recipient=assigned_to,
        notification_type='bug_assigned',
        title=title,
        message=message,
        sender=sender,
        priority='high',
        related_vulnerability=vulnerability,
        action_url=action_url,
    )


def notify_bug_resolved(vulnerability, sender):
    """Notify reporter and project owner when bug is resolved"""
    title = f'Bug Resolved: {vulnerability.vulnerability_code}'
    message = f'Bug {vulnerability.vulnerability_code} has been resolved and is waiting for auto-close.'
    action_url = f'/vulnerabilities/{vulnerability.pk}/'

    # Notify reporter
    if vulnerability.reported_by and vulnerability.reported_by != sender:
        create_notification(
            recipient=vulnerability.reported_by,
            notification_type='bug_resolved',
            title=title,
            message=message,
            sender=sender,
            priority='medium',
            related_vulnerability=vulnerability,
            action_url=action_url,
        )

    # Notify project owner
    if vulnerability.asset.project_owner and vulnerability.asset.project_owner != sender:
        create_notification(
            recipient=vulnerability.asset.project_owner,
            notification_type='bug_resolved',
            title=title,
            message=message,
            sender=sender,
            priority='medium',
            related_asset=vulnerability.asset,
            related_vulnerability=vulnerability,
            action_url=action_url,
        )


def notify_bug_reopened(vulnerability, sender):
    """Notify assigned user when bug is reopened"""
    if vulnerability.assigned_to and vulnerability.assigned_to != sender:
        title = f'Bug Reopened: {vulnerability.vulnerability_code}'
        message = f'Bug {vulnerability.vulnerability_code} has been reopened. Please address the issues.'
        action_url = f'/vulnerabilities/{vulnerability.pk}/'

        create_notification(
            recipient=vulnerability.assigned_to,
            notification_type='bug_reopened',
            title=title,
            message=message,
            sender=sender,
            priority='high',
            related_vulnerability=vulnerability,
            action_url=action_url,
        )


def notify_bug_auto_closed(vulnerability):
    """Notify related users when bug is auto-closed"""
    title = f'Bug Auto Closed: {vulnerability.vulnerability_code}'
    message = f'Bug {vulnerability.vulnerability_code} has been automatically closed after 10 days.'
    action_url = f'/vulnerabilities/{vulnerability.pk}/'

    # Notify reporter
    if vulnerability.reported_by:
        create_notification(
            recipient=vulnerability.reported_by,
            notification_type='bug_auto_closed',
            title=title,
            message=message,
            priority='info',
            related_vulnerability=vulnerability,
            action_url=action_url,
        )

    # Notify assigned user
    if vulnerability.assigned_to:
        create_notification(
            recipient=vulnerability.assigned_to,
            notification_type='bug_auto_closed',
            title=title,
            message=message,
            priority='info',
            related_vulnerability=vulnerability,
            action_url=action_url,
        )

    # Notify project owner
    if vulnerability.asset.project_owner:
        create_notification(
            recipient=vulnerability.asset.project_owner,
            notification_type='bug_auto_closed',
            title=title,
            message=message,
            priority='info',
            related_asset=vulnerability.asset,
            related_vulnerability=vulnerability,
            action_url=action_url,
        )


def notify_critical_bug_created(vulnerability, sender):
    """Notify everyone who may see all vulnerabilities when a critical one is reported"""
    title = f'CRITICAL BUG CREATED: {vulnerability.vulnerability_code}'
    message = f'Critical bug detected in {vulnerability.asset.asset_name}: {vulnerability.title}'
    action_url = f'/vulnerabilities/{vulnerability.pk}/'

    for recipient in active_users_with('vulnerabilities.view'):
        if recipient != sender:
            create_notification(
                recipient=recipient,
                notification_type='critical_bug_created',
                title=title,
                message=message,
                sender=sender,
                priority='critical',
                related_asset=vulnerability.asset,
                related_vulnerability=vulnerability,
                action_url=action_url,
            )


def notify_auto_close_reminder(vulnerability, since):
    """Remind the assigned user, unless they were reminded after `since`. Returns whether it was sent."""
    recipient = vulnerability.assigned_to
    kind = 'auto_close_reminder'
    if Notification.objects.filter(
        recipient=recipient, notification_type=kind, related_vulnerability=vulnerability, created_at__gte=since
    ).exists():
        return False
    closes = date_format(timezone.localtime(vulnerability.auto_close_at), r'j F Y \a\t H:i')
    create_notification(
        recipient=recipient,
        notification_type=kind,
        title=f'Auto-Close Reminder: {vulnerability.vulnerability_code}',
        message=f'Bug {vulnerability.vulnerability_code} will close automatically on {closes} unless it is reopened.',
        priority='medium',
        related_vulnerability=vulnerability,
        action_url=f'/vulnerabilities/{vulnerability.pk}/',
    )
    return True


def notify_job_failed(*, name, job_id, **signal):
    """Tell each Super Admin, unless they have an unread message about the same job."""
    label = name.rsplit('.', 1)[-1].replace('_', ' ')
    title = f'Background job failed: {label}'
    told = Notification.objects.filter(title=title, is_read=False, is_deleted=False).values('recipient')
    for recipient in active_super_admins().exclude(pk__in=told):
        # The error itself may contain secrets or target names, so it stays in the log.
        create_notification(
            recipient=recipient,
            notification_type='system_alert',
            title=title,
            message=f'Job {job_id} stopped with an error and will not be tried again. The worker log has the reason.',
            priority='high',
            action_url=reverse('admin:procrastinate_procrastinatejob_change', args=[job_id])
            if recipient.is_superuser and recipient.is_staff
            else '',
        )
