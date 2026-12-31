from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class User(AbstractUser):
    SUPER_ADMIN = 'super_admin'
    ROLE_CHOICES = [
        (SUPER_ADMIN, 'Super Admin'),
        ('security_team', 'Security Team'),
        ('software_team', 'Software Team'),
        ('project_owner', 'Project Owner'),
        ('management_viewer', 'Management Viewer'),
    ]

    role = models.CharField(max_length=50, choices=ROLE_CHOICES, default='security_team')
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=100, blank=True)
    designation = models.CharField(max_length=100, blank=True)
    must_change_password = models.BooleanField(default=False)  # after an administrator has set it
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
        ]

    def __str__(self):
        return f'{self.get_full_name()} ({self.get_role_display()})'

    def save(self, *args, **kwargs):
        if self.is_superuser and self.role != self.SUPER_ADMIN:
            self.role = self.SUPER_ADMIN
        super().save(*args, **kwargs)

    def is_super_admin(self):
        return self.is_superuser or self.role == self.SUPER_ADMIN

    def is_security_team(self):
        return self.role == 'security_team'

    def is_software_team(self):
        return self.role == 'software_team'

    def is_project_owner(self):
        return self.role == 'project_owner'

    def is_management_viewer(self):
        return self.role == 'management_viewer'
