from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_POST

from apps.vulnerabilities.forms import EvidenceForm
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services import evidence
from core.permissions.views import get_permitted, permission_required


@permission_required(evidence.MANAGE)
@require_POST
def evidence_upload(request, pk):
    item = get_permitted(Vulnerability.objects, request.user, evidence.MANAGE, visible='vulnerabilities.view', pk=pk)
    form = EvidenceForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            evidence.upload(request.user, item, form.cleaned_data['file'])
        except ValidationError as error:
            form.add_error('file', error)
    if form.errors:
        messages.error(request, form.errors['file'][0])
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)


@permission_required(evidence.VIEW)
@require_GET
def evidence_download(request, pk):
    stream, name = evidence.download(request.user, pk)
    response = FileResponse(stream, as_attachment=True, filename=name, content_type='application/octet-stream')
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response


@permission_required(evidence.MANAGE)
@require_POST
def evidence_delete(request, pk):
    item_id = evidence.delete(request.user, pk)
    return redirect('vulnerabilities:vulnerability_detail', pk=item_id)
