from django.contrib.auth import get_user_model
from django.db import models

from .vulnerability import Vulnerability

User = get_user_model()


class RetestResult(models.Model):
    RESULT_CHOICES = [
        ('passed', 'Passed'),
        ('failed', 'Failed'),
        ('partially_fixed', 'Partially Fixed'),
    ]

    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name='retest_results')
    retested_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    result = models.CharField(max_length=50, choices=RESULT_CHOICES)
    note = models.TextField(blank=True)
    retest_date = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Retest for {self.vulnerability.vulnerability_code}: {self.get_result_display()}'
