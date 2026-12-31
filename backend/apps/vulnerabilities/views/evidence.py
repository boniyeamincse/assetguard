from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect

from apps.vulnerabilities.models import Vulnerability, VulnerabilityEvidence


@login_required
def evidence_upload(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    if request.method == 'POST':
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


@login_required
def evidence_delete(request, pk):
    evidence = get_object_or_404(VulnerabilityEvidence, pk=pk)
    vulnerability_pk = evidence.vulnerability.pk
    evidence.delete()
    return redirect('vulnerabilities:vulnerability_detail', pk=vulnerability_pk)
