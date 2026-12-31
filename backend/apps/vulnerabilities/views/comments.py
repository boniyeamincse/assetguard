from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect

from apps.vulnerabilities.models import Vulnerability, VulnerabilityComment


@login_required
def comment_add(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    if request.method == 'POST':
        comment_text = request.POST.get('comment')
        if comment_text:
            VulnerabilityComment.objects.create(vulnerability=vulnerability, user=request.user, comment=comment_text)
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)
