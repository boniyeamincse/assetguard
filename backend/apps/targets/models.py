from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from core.permissions import ScopedQuerySet
from core.utilities.addresses import Kind

MAX_SPEED = 100


class TargetQuerySet(ScopedQuerySet):
    def expired(self):
        return self.filter(approval_status='approved', approval_expires_on__lt=timezone.localdate())

    def approved(self):
        """SCN-1: only these may be scanned."""
        return self.filter(approval_status='approved').exclude(approval_expires_on__lt=timezone.localdate())


class Target(models.Model):
    """An address the organisation may scan once a Super Admin approves it."""

    class Approval(models.TextChoices):
        PENDING = 'pending', 'Waiting for approval'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'
        REVOKED = 'revoked', 'Withdrawn'

    kind = models.CharField(max_length=10, choices=Kind, editable=False)
    value = models.CharField('address', max_length=253, editable=False)
    include_subdomains = models.BooleanField(default=False)
    include_resolved_ips = models.BooleanField('include the addresses the domain points to', default=False)
    allow_injection_tests = models.BooleanField(default=False)
    max_requests_per_second = models.PositiveSmallIntegerField(
        'requests per second', default=10, validators=[MinValueValidator(1), MaxValueValidator(MAX_SPEED)]
    )
    scan_window_start = models.TimeField('scan only from', null=True, blank=True)
    scan_window_end = models.TimeField('until', null=True, blank=True)
    permission_note = models.CharField('why you may scan it', max_length=500)

    approval_status = models.CharField(
        max_length=10, choices=Approval, default=Approval.PENDING, editable=False, db_index=True
    )
    # The last person who asked for approval: whoever added the target or last changed its scope.
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+', editable=False
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+', editable=False
    )
    approved_at = models.DateTimeField(null=True, editable=False)
    approval_expires_on = models.DateField(null=True, editable=False)  # the last day it is valid
    decision_note = models.CharField(max_length=500, blank=True, editable=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+', editable=False
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TargetQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at', '-pk']
        constraints = [
            models.UniqueConstraint(
                fields=['kind', 'value'],
                name='targets_target_unique_value',
                violation_error_message='This target is already in the list.',
            ),
            models.CheckConstraint(
                condition=Q(kind='domain') | Q(include_subdomains=False, include_resolved_ips=False),
                name='targets_target_domain_options',
                violation_error_message='Subdomains and the addresses behind a name can be included only for a domain.',
            ),
            models.CheckConstraint(
                condition=Q(max_requests_per_second__range=(1, MAX_SPEED)), name='targets_target_speed'
            ),
            models.CheckConstraint(
                condition=Q(scan_window_start__isnull=True, scan_window_end__isnull=True)
                | Q(scan_window_start__isnull=False, scan_window_end__isnull=False)
                & ~Q(scan_window_start=F('scan_window_end')),
                name='targets_target_scan_window',
                violation_error_message='Enter two different times for the scan window, or leave both empty.',
            ),
        ]

    def __str__(self):
        return self.value

    @property
    def has_expired(self):
        return (
            self.approval_status == self.Approval.APPROVED
            and self.approval_expires_on is not None
            and self.approval_expires_on < timezone.localdate()
        )

    @property
    def is_approved(self):
        return self.approval_status == self.Approval.APPROVED and not self.has_expired

    @property
    def status_label(self):
        return 'Approval expired' if self.has_expired else self.get_approval_status_display()

    @property
    def version(self):
        return self.updated_at.isoformat()

    def is_own(self, user):
        """Whether approving this target would be deciding on the user's own request."""
        return user.pk in (self.created_by_id, self.requested_by_id)


class Exclusion(models.Model):
    """Something inside a target that must never be contacted. It always wins over the scope (SCN-2)."""

    class Kind(models.TextChoices):
        IP = 'ip', 'IP address'
        CIDR = 'cidr', 'Network range'
        DOMAIN = 'domain', 'Host name'
        PATH = 'path', 'Web path'

    target = models.ForeignKey(Target, on_delete=models.CASCADE, related_name='exclusions')
    kind = models.CharField(max_length=10, choices=Kind, editable=False)
    value = models.CharField(max_length=500, editable=False)
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['kind', 'value']
        constraints = [
            models.UniqueConstraint(
                fields=['target', 'value'],
                name='targets_exclusion_unique_value',
                violation_error_message='This is already excluded.',
            )
        ]

    def __str__(self):
        return self.value
