from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Q

from apps.teams.models import Team
from apps.vulnerabilities.constants import OPEN_STATUSES
from core.permissions import ScopedQuerySet
from core.utilities import next_yearly_code

User = get_user_model()

RISK_POINTS = {'critical': 10, 'high': 7, 'medium': 4, 'low': 2, 'informational': 1}  # RSK-1


class AssetQuerySet(ScopedQuerySet):
    """To view, a person or team also reaches the assets of the vulnerabilities they work on."""

    def own(self, user, code):
        owned = Q(project_owner=user)
        if code == 'assets.view':
            return owned | Q(vulnerabilities__assigned_to=user) | Q(vulnerabilities__reported_by=user)
        return owned

    def of_teams(self, teams, code):
        responsible = Q(software_team__in=teams) | Q(security_team__in=teams)
        return responsible | Q(vulnerabilities__assigned_team__in=teams) if code == 'assets.view' else responsible


class Asset(models.Model):
    class Origin(models.TextChoices):
        MANUAL = 'manual', 'Added by a person'
        DISCOVERED = 'discovered', 'Found by a scan'

    ASSET_TYPE_CHOICES = [
        ('web_app', 'Web Application'),
        ('mobile_app', 'Mobile Application'),
        ('api', 'API'),
        ('database', 'Database'),
        ('server', 'Server'),
        ('network_device', 'Network Device'),
        ('desktop_app', 'Desktop Application'),
        ('cloud_service', 'Cloud Service'),
    ]

    CRITICALITY_CHOICES = [
        ('critical', 'Critical'),
        ('high', 'High'),
        ('medium', 'Medium'),
        ('low', 'Low'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('retired', 'Retired'),
    ]

    asset_code = models.CharField(max_length=20, unique=True, editable=False)
    asset_name = models.CharField(max_length=200)
    domain = models.CharField(max_length=255, blank=True)
    request_id = models.CharField(max_length=100, blank=True)
    asset_type = models.CharField(max_length=50, choices=ASSET_TYPE_CHOICES)
    description = models.TextField(blank=True)
    business_owner = models.CharField(max_length=150, blank=True)
    project_owner = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_assets'
    )
    software_team = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='software_assets'
    )
    security_team = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='security_assets'
    )
    technology_stack = models.TextField(blank=True)
    production_url = models.URLField(blank=True)
    staging_url = models.URLField(blank=True)
    repository_url = models.URLField(blank=True)
    server_ip = models.CharField(max_length=50, blank=True)
    database_name = models.CharField(max_length=100, blank=True)
    criticality = models.CharField(max_length=20, choices=CRITICALITY_CHOICES, default='medium')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    origin = models.CharField(max_length=10, choices=Origin, default=Origin.MANUAL, editable=False)
    # When a scan saw it. Empty until then.
    first_seen = models.DateTimeField(null=True, editable=False)
    last_seen = models.DateTimeField(null=True, editable=False)
    merged_into = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, editable=False, related_name='merged')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_assets')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = AssetQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.asset_code} - {self.asset_name}'

    def save(self, *args, **kwargs):
        if not self.asset_code:
            self.asset_code = next_yearly_code(Asset, 'asset_code', 'AST')
        super().save(*args, **kwargs)

    # The methods below count ``visible_vulnerabilities``, which selectors.assets.with_vulnerabilities loads for one
    # user. Without it they fail, rather than counting vulnerabilities the user may not see (ACC-4).

    def _open(self):
        return [item for item in self.visible_vulnerabilities if item.status in OPEN_STATUSES]

    def _count_status(self, *statuses):
        return sum(item.status in statuses for item in self.visible_vulnerabilities)

    def get_vulnerability_count(self):
        return len(self.visible_vulnerabilities)

    def get_open_vulnerability_count(self):
        return len(self._open())

    def get_closed_vulnerability_count(self):
        return self._count_status('closed', 'risk_accepted', 'auto_closed')

    def get_in_progress_vulnerability_count(self):
        return self._count_status('in_progress')

    def get_critical_vulnerability_count(self):
        return sum(item.severity == 'critical' for item in self._open())

    def calculate_risk_score(self):
        return sum(RISK_POINTS[item.severity] for item in self._open())

    def get_risk_rating(self):
        score = self.calculate_risk_score()
        if score <= 10:
            return 'Low Risk'
        if score <= 30:
            return 'Medium Risk'
        if score <= 60:
            return 'High Risk'
        return 'Critical Risk'
