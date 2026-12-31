from django.contrib.auth import get_user_model
from django.db import models

from .vulnerability import Vulnerability

User = get_user_model()


class VulnerabilityStatusHistory(models.Model):
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name='status_history')
    previous_due_date = models.DateTimeField(null=True, editable=False)
    old_status = models.CharField(max_length=50, blank=True)
    new_status = models.CharField(max_length=50)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.vulnerability.vulnerability_code}: {self.old_status} → {self.new_status}'
