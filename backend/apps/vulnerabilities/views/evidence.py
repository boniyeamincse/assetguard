from django.http import FileResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_POST

from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services import evidence
from core.permissions.views import get_permitted, permission_required


@permission_required(evidence.MANAGE)
@require_POST
def evidence_upload(request, pk):
    item = get_permitted(Vulnerability.objects, request.user, evidence.MANAGE, visible='vulnerabilities.view', pk=pk)
    file = request.FILES.get('file')
    if file:
        evidence.upload(request.user, item, file)
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)


@permission_required(evidence.VIEW)
@require_GET
def evidence_download(request, pk):
    stream, name = evidence.download(request.user, pk)
    return FileResponse(stream, as_attachment=True, filename=name, content_type='application/octet-stream')


@permission_required(evidence.MANAGE)
@require_POST
def evidence_delete(request, pk):
    item_id = evidence.delete(request.user, pk)
    return redirect('vulnerabilities:vulnerability_detail', pk=item_id)
