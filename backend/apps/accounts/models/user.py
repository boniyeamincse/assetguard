from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.functional import cached_property

from core.permissions.catalog import SUPER_ADMIN

from .role import Role


class User(AbstractUser):
    # The default gives the least access: only work assigned to the user.
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, db_column='role', related_name='users', default='software_team'
    )
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=100, blank=True)
    designation = models.CharField(max_length=100, blank=True)
    must_change_password = models.BooleanField(default=False)  # after an administrator has set it
    expires_on = models.DateField('Access ends on', null=True, blank=True)  # the last day the user can sign in
    profile_picture = models.ImageField(upload_to='profile_pictures/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                Lower('email'),
                condition=~Q(email=''),
                name='accounts_user_unique_email',
                violation_error_message='Email already in use.',
            ),
            # Otherwise the last administrator could disappear on a date (ACC-9).
            models.CheckConstraint(
                condition=Q(expires_on=None) | ~Q(role=SUPER_ADMIN),
                name='accounts_super_admin_no_end_date',
                violation_error_message='A Super Admin account cannot have an end date.',
            ),
        ]

    def __str__(self):
        return f'{self.get_full_name()} ({self.role})'

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role_id = SUPER_ADMIN
        super().save(*args, **kwargs)

    @property
    def is_invited(self):
        """Has not yet chosen a password with the emailed link."""
        return self.is_active and not self.has_usable_password()

    @property
    def has_expired(self):
        return self.expires_on is not None and self.expires_on < timezone.localdate()

    def is_super_admin(self):
        return self.is_superuser or self.role_id == SUPER_ADMIN

    @cached_property
    def team_permissions(self):
        """Permissions in each active team, by team. Read once for each request."""
        memberships = self.memberships.filter(team__status='active')
        return dict(memberships.values_list('team_id', 'role__permissions'))
