from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.vulnerabilities.models import Vulnerability
from core.permissions import ScopedQuerySet

from .constants import ACTIVE, ProfileKind, ScanStatus, StageName, StageStatus

PROFILE_SETTINGS = {'ports': ('common', 'all')}


def validate_settings(value):
    if not isinstance(value, dict):
        raise ValidationError('Profile settings must be an object.')
    for name, chosen in value.items():
        if chosen not in PROFILE_SETTINGS.get(name, ()):
            raise ValidationError(f'"{name}" is not a known setting, or its value is not allowed.')


class Profile(models.Model):
    """What a scan does."""

    name = models.CharField(max_length=60, unique=True)
    kind = models.CharField(max_length=10, choices=ProfileKind)
    settings = models.JSONField(default=dict, blank=True, validators=[validate_settings])
    is_builtin = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ['pk']

    def __str__(self):
        return self.name


class ScanQuerySet(ScopedQuerySet):
    def active(self):
        return self.filter(status__in=ACTIVE)


class Scan(models.Model):
    """One scan of one target, with what was approved and chosen at that moment."""

    target = models.ForeignKey('targets.Target', on_delete=models.PROTECT, related_name='scans')
    profile = models.ForeignKey(Profile, on_delete=models.PROTECT, related_name='scans')
    status = models.CharField(max_length=10, choices=ScanStatus, default=ScanStatus.QUEUED)
    status_note = models.CharField(max_length=300, blank=True)  # why it was cancelled or has no result
    scope_snapshot = models.JSONField()
    settings_snapshot = models.JSONField()
    resolved_addresses = models.JSONField(default=list)  # of the names in the target, looked up by this scan
    tool_versions = models.JSONField(default=dict)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    queued_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    cancel_requested_at = models.DateTimeField(null=True)
    heartbeat_at = models.DateTimeField(null=True)  # the scanner was still working on it
    run_number = models.PositiveIntegerField(default=0)  # goes up at each start, to tell an old scanner to stop
    recoveries = models.PositiveSmallIntegerField(default=0)
    checkpoint = models.JSONField(default=dict)  # how far it came; see Work.save()

    objects = ScanQuerySet.as_manager()

    class Meta:
        ordering = ['-queued_at', '-pk']
        constraints = [
            models.UniqueConstraint(
                fields=['target', 'profile'], condition=Q(status__in=ACTIVE), name='scans_scan_one_active'
            ),
            models.CheckConstraint(
                condition=Q(status__in=ACTIVE, finished_at=None) | ~Q(status__in=ACTIVE) & Q(finished_at__isnull=False),
                name='scans_scan_finished_at',
            ),
        ]

    def __str__(self):
        return f'{self.target} ({self.profile})'


class Stage(models.Model):
    scan = models.ForeignKey(Scan, on_delete=models.CASCADE, related_name='stages')
    name = models.CharField(max_length=10, choices=StageName)
    position = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=10, choices=StageStatus, default=StageStatus.PENDING)
    done = models.PositiveIntegerField(default=0)  # "12 of 40 hosts"
    total = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    error_summary = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['scan', 'position']
        constraints = [models.UniqueConstraint(fields=['scan', 'name'], name='scans_stage_unique_name')]

    def __str__(self):
        return self.get_name_display()


class Finding(models.Model):
    """A vulnerability as seen in one scan. The vulnerability itself lives on between scans."""

    class Confidence(models.TextChoices):
        CONFIRMED = 'confirmed', 'Confirmed'
        LIKELY = 'likely', 'Likely'
        POTENTIAL = 'potential', 'Potential'

    scan = models.ForeignKey(Scan, on_delete=models.CASCADE, related_name='findings')
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name='findings')
    check_id = models.CharField(max_length=200)
    severity = models.CharField(max_length=20, choices=Vulnerability.SEVERITY_CHOICES)
    confidence = models.CharField(max_length=10, choices=Confidence)
    location = models.CharField(max_length=2000, blank=True)
    parameter = models.CharField(max_length=200, blank=True)
    request = models.TextField(blank=True)
    response_excerpt = models.TextField(blank=True)
    observed_at = models.DateTimeField()

    class Meta:
        ordering = ['-observed_at', '-pk']
        constraints = [
            models.UniqueConstraint(fields=['scan', 'vulnerability'], name='scans_finding_unique_vulnerability')
        ]

    def __str__(self):
        return f'{self.check_id}: {self.location}'
