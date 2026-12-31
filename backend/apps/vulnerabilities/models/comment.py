from django.contrib.auth import get_user_model
from django.db import models

from .vulnerability import Vulnerability

User = get_user_model()


class VulnerabilityComment(models.Model):
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Comment on {self.vulnerability.vulnerability_code} by {self.user}'
