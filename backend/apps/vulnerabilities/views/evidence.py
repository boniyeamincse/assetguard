from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.vulnerabilities.models import Vulnerability, VulnerabilityEvidence
from core.permissions import can
from core.permissions.views import get_permitted, permission_required

MANAGE = 'vulnerabilities.manage_evidence'


@permission_required(MANAGE)
@require_POST
def evidence_upload(request, pk):
    vulnerability = get_permitted(Vulnerability.objects, request.user, MANAGE, visible='vulnerabilities.view', pk=pk)
    file = request.FILES.get('file')
    if file:
        VulnerabilityEvidence.objects.create(
            vulnerability=vulnerability,
            uploaded_by=request.user,
            file=file,
            file_name=file.name,
            file_type=file.content_type,
            file_size=file.size,
        )
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)


@permission_required(MANAGE)
@require_POST
def evidence_delete(request, pk):
    """Delete one's own upload, or any upload with the triage permission."""
    visible = Vulnerability.objects.allowed(request.user, 'vulnerabilities.view_evidence')
    evidence = get_object_or_404(VulnerabilityEvidence, pk=pk, vulnerability__in=visible)
    vulnerability = evidence.vulnerability
    own = evidence.uploaded_by == request.user and can(request.user, MANAGE, vulnerability)
    if not own and not can(request.user, 'vulnerabilities.triage', vulnerability):
        raise PermissionDenied
    evidence.delete()
    return redirect('vulnerabilities:vulnerability_detail', pk=vulnerability.pk)
