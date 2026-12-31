from django.contrib.auth import get_user_model
from django.db import models

from .actions import ACTIONS

User = get_user_model()


class AuditLog(models.Model):
    """One action. Written only by services.record(). A database trigger refuses changes and deletion."""

    # PostgreSQL clears this link only when the referenced account is deleted.
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING, null=True)
    user_name = models.CharField(max_length=150, blank=True)  # still readable after the user is deleted
    action = models.CharField(max_length=100, db_index=True)
    record_type = models.CharField(max_length=100, blank=True)
    record_id = models.CharField(max_length=64, blank=True)
    record_label = models.CharField(max_length=255, blank=True)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.user_name or "Nobody"}: {self.action} {self.record_label}'.strip()

    def get_action_display(self):
        return ACTIONS.get(self.action, self.action)

    def changes(self):
        """The changed values for the page: name, old, new."""
        old, new = self.old_value or {}, self.new_value or {}
        return [(name.replace('_', ' ').capitalize(), old.get(name), new.get(name)) for name in {**old, **new}]
