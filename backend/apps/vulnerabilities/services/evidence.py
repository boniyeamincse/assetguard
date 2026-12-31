from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.audit.services import record
from apps.vulnerabilities.models import Vulnerability, VulnerabilityEvidence
from core.permissions import can, require

from .evidence_files import validate_upload

MANAGE = 'vulnerabilities.manage_evidence'
VIEW = 'vulnerabilities.view_evidence'


@transaction.atomic
def upload(actor, item, file):
    item = get_object_or_404(Vulnerability.objects.select_for_update(), pk=item.pk)
    require(actor, MANAGE, item)
    data, mime = validate_upload(file)
    evidence = VulnerabilityEvidence.objects.create(
        vulnerability=item,
        uploaded_by=actor,
        file=ContentFile(data, name=file.name),
        file_name=file.name,
        file_type=mime,
        file_size=len(data),
    )
    record(actor, 'evidence.uploaded', evidence, label=item.vulnerability_code, new={'size': evidence.file_size})


def _visible(actor, pk, *, lock=False):
    visible = Vulnerability.objects.allowed(actor, VIEW)
    records = VulnerabilityEvidence.objects.select_related('vulnerability')
    if lock:
        records = records.select_for_update()
    return get_object_or_404(records, pk=pk, vulnerability__in=visible)


@transaction.atomic
def download(actor, pk):
    evidence = _visible(actor, pk)
    try:
        stream = evidence.file.open('rb')
    except FileNotFoundError as error:
        raise Http404 from error
    record(actor, 'evidence.viewed', evidence, label=evidence.vulnerability.vulnerability_code)
    return stream, evidence.file_name


@transaction.atomic
def delete(actor, pk):
    evidence = _visible(actor, pk, lock=True)
    item = evidence.vulnerability
    own = evidence.uploaded_by_id == actor.pk and can(actor, MANAGE, item)
    if not own and not can(actor, 'vulnerabilities.triage', item):
        raise PermissionDenied
    record(actor, 'evidence.deleted', evidence, label=item.vulnerability_code, old={'size': evidence.file_size})
    evidence.deleted_at = timezone.now()
    evidence.deleted_by = actor
    evidence.save(update_fields=['deleted_at', 'deleted_by'])
    return item.pk
