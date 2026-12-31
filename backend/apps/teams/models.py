from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import Role
from core.permissions import ScopedQuerySet

User = get_user_model()


class TeamQuerySet(ScopedQuerySet):
    def with_member_count(self):
        return self.annotate(people=models.Count('memberships'))

    def active(self):
        return self.filter(status='active')

    def own(self, user, code):
        return Q(memberships__user=user)

    def of_teams(self, teams, code):
        return Q(pk__in=teams)


class Team(models.Model):
    TEAM_TYPE_CHOICES = [
        ('security', 'Security Team'),
        ('software', 'Software Team'),
        ('management', 'Management Team'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ]

    team_name = models.CharField(max_length=150, unique=True)
    team_type = models.CharField(max_length=50, choices=TEAM_TYPE_CHOICES)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    members = models.ManyToManyField(User, through='Membership', related_name='teams', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TeamQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.team_name

    def member_count(self):
        return self.members.count()


class Membership(models.Model):
    """One person in one team, with a role that applies only to that team."""

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='memberships')
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name='memberships', default=Role.TEAM_MEMBER)
    joined_at = models.DateTimeField(default=timezone.now, null=True, editable=False)  # empty: before this was stored

    class Meta:
        ordering = ['user__first_name', 'user__username']
        constraints = [models.UniqueConstraint(fields=['team', 'user'], name='teams_membership_unique')]

    def __str__(self):
        return f'{self.user} in {self.team}: {self.role}'
