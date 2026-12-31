"""Actions on one vulnerability. The services check the permission for the record."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.vulnerabilities.forms import AssignForm
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services import workflow
from core.permissions.views import permission_required


def _get_visible(request, pk):
    return get_object_or_404(Vulnerability.objects.allowed(request.user, 'vulnerabilities.view'), pk=pk)


def _to_detail(pk):
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)


@permission_required('vulnerabilities.assign')
@require_POST
def vulnerability_assign(request, pk):
    vulnerability = _get_visible(request, pk)
    form = AssignForm(request.POST, actor=request.user)
    if form.is_valid():
        chosen = form.cleaned_data
        workflow.assign(vulnerability, request.user, user=chosen['assigned_to'], team=chosen['assigned_team'])
    else:
        messages.error(request, 'You can assign only to active people and teams in the list.')
    return _to_detail(pk)


@permission_required('vulnerabilities.triage')
@require_POST
def vulnerability_update_status(request, pk):
    vulnerability = _get_visible(request, pk)
    new_status = request.POST.get('status')
    if new_status:
        workflow.update_status(vulnerability, new_status, request.user)
    return _to_detail(pk)


@permission_required('vulnerabilities.retest')
@require_POST
def vulnerability_retest(request, pk):
    vulnerability = _get_visible(request, pk)
    result = request.POST.get('result')
    if result:
        workflow.record_retest(vulnerability, result, request.POST.get('note', ''), request.user)
    return _to_detail(pk)


@permission_required('vulnerabilities.triage')
@require_POST
def vulnerability_close(request, pk):
    workflow.close(_get_visible(request, pk), request.user)
    return _to_detail(pk)


@permission_required('vulnerabilities.reopen')
@require_POST
def vulnerability_reopen(request, pk):
    workflow.reopen(_get_visible(request, pk), request.user)
    return _to_detail(pk)


@permission_required('vulnerabilities.work')
@require_POST
def resolve_bug(request, pk):
    workflow.resolve(_get_visible(request, pk), request.user, request.POST.get('resolution_note', ''))
    return _to_detail(pk)


@permission_required('vulnerabilities.reopen')
@require_POST
def reopen_bug(request, pk):
    workflow.reopen_resolved(_get_visible(request, pk), request.user)
    return _to_detail(pk)


@permission_required('vulnerabilities.work')
@require_POST
def mark_in_progress(request, pk):
    vulnerability = _get_visible(request, pk)
    if vulnerability.status in ('assigned', 'reopened'):
        workflow.start_progress(vulnerability, request.user)
    return _to_detail(pk)
