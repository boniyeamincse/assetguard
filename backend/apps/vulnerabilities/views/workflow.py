from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect

from apps.teams.models import Team
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services import workflow

User = get_user_model()


def _to_detail(pk):
    return redirect('vulnerabilities:vulnerability_detail', pk=pk)


@login_required
def vulnerability_assign(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    if request.method == 'POST':
        user_id = request.POST.get('assigned_to')
        team_id = request.POST.get('assigned_team')
        workflow.assign(
            vulnerability,
            request.user,
            user=get_object_or_404(User, pk=user_id) if user_id else None,
            team=get_object_or_404(Team, pk=team_id) if team_id else None,
        )
    return _to_detail(pk)


@login_required
def vulnerability_update_status(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status:
            workflow.update_status(vulnerability, new_status, request.user)
    return _to_detail(pk)


@login_required
def vulnerability_retest(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    if request.method == 'POST':
        result = request.POST.get('result')
        if result:
            workflow.record_retest(vulnerability, result, request.POST.get('note', ''), request.user)
    return _to_detail(pk)


@login_required
def vulnerability_close(request, pk):
    workflow.close(get_object_or_404(Vulnerability, pk=pk), request.user)
    return _to_detail(pk)


@login_required
def vulnerability_reopen(request, pk):
    workflow.reopen(get_object_or_404(Vulnerability, pk=pk), request.user)
    return _to_detail(pk)


@login_required
def resolve_bug(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    user = request.user
    allowed = user == vulnerability.assigned_to or user.is_super_admin() or user.role_id == 'software_team'
    if allowed and request.method == 'POST':
        workflow.resolve(vulnerability, user, request.POST.get('resolution_note', ''))
    return _to_detail(pk)


@login_required
def reopen_bug(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    user = request.user
    if user.is_super_admin() or user.role_id == 'security_team' or vulnerability.asset.project_owner == user:
        workflow.reopen_resolved(vulnerability, user)
    return _to_detail(pk)


@login_required
def mark_in_progress(request, pk):
    vulnerability = get_object_or_404(Vulnerability, pk=pk)
    allowed = request.user == vulnerability.assigned_to or request.user.is_super_admin()
    if allowed and vulnerability.status in ('assigned', 'reopened'):
        workflow.start_progress(vulnerability, request.user)
    return _to_detail(pk)
