from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.db import models

from .vulnerability import Vulnerability

User = get_user_model()


class EvidenceStorage(FileSystemStorage):
    """Existing files stay in MEDIA_ROOT. Access goes through the audited view."""

    def url(self, name):
        raise NotImplementedError('Evidence files have no public URL.')


def evidence_path(instance, filename):
    return f'evidences/{uuid4().hex}'


class ActiveEvidenceManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class VulnerabilityEvidence(models.Model):
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name='evidences')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    file = models.FileField(upload_to=evidence_path, storage=EvidenceStorage())
    file_name = models.CharField(max_length=255)
    file_type = models.CharField(max_length=128)
    file_size = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)
    deleted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='+', editable=False)

    objects = ActiveEvidenceManager()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Evidence for {self.vulnerability.vulnerability_code}'
