from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from apps.vulnerabilities.models import Vulnerability, VulnerabilityComment
from core.permissions.views import get_permitted, permission_required

COMMENT = 'vulnerabilities.comment'


@permission_required(COMMENT)
@require_POST
def comment_add(request, pk):
    vulnerability = get_permitted(Vulnerability.objects, request.user, COMMENT, visible='vulnerabilities.view', pk=pk)
    comment_text = request.POST.get('comment')
    if comment_text:
        VulnerabilityComment.objects.create(vulnerability=vulnerability, user=request.user, comment=comment_text)
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)
