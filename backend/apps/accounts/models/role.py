from django.db import models
from django.db.models.functions import Lower

from core.permissions.catalog import PERMISSIONS, SUPER_ADMIN


class Role(models.Model):
    """A named set of permissions, given to an account or to a member of a team."""

    class Kind(models.TextChoices):
        ACCOUNT = 'account', 'Account role'
        TEAM = 'team', 'Team role'

    class Scope(models.TextChoices):
        ALL = 'all', 'All records'
        OWN = 'own', 'Only their own work'

    TEAM_LEADER = 'team_leader'
    TEAM_MEMBER = 'team_member'

    code = models.SlugField(max_length=50, primary_key=True)
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=200, blank=True)
    kind = models.CharField(max_length=10, choices=Kind, default=Kind.ACCOUNT, editable=False)
    # Account roles only. A team role always covers the records of its team.
    scope = models.CharField('applies to', max_length=10, choices=Scope, default=Scope.OWN)
    permissions = models.JSONField(default=list, blank=True)
    is_system = models.BooleanField(default=False, editable=False)  # built in: cannot be renamed or deleted
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_system', 'created_at', 'name']
        constraints = [
            models.UniqueConstraint(
                Lower('name'),
                name='accounts_role_unique_name',
                violation_error_message='Another role has this name.',
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def is_super_admin(self):
        return self.pk == SUPER_ADMIN

    @property
    def is_team_role(self):
        return self.kind == self.Kind.TEAM

    @property
    def covers_all(self):
        return self.scope == self.Scope.ALL

    @property
    def permission_labels(self):
        return [PERMISSIONS[code].label for code in self.permissions if code != 'audit.view' or self.is_super_admin]
