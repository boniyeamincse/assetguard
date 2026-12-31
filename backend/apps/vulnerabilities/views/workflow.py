"""POST actions for a visible vulnerability. Services recheck access under lock."""

from functools import wraps

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from apps.vulnerabilities.forms import AssignForm, ReasonForm, ResolveForm, RetestForm, StatusForm
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.services import workflow
from core.permissions.views import get_permitted, permission_required


def action(permission, form_class=None):
    def decorate(view):
        @permission_required(permission)
        @require_POST
        @wraps(view)
        def submit(request, pk):
            get_permitted(Vulnerability.objects, request.user, permission, visible='vulnerabilities.view', pk=pk)
            fields = {}
            if form_class:
                kwargs = {'actor': request.user} if form_class is AssignForm else {}
                form = form_class(request.POST, **kwargs)
                if not form.is_valid():
                    for field, errors in form.errors.items():
                        messages.error(request, f'{form[field].label}: {errors[0]}')
                    return redirect('vulnerabilities:vulnerability_detail', pk=pk)
                fields = form.cleaned_data
            try:
                view(pk, request.user, **fields)
            except ValidationError as error:
                messages.error(request, error.messages[0])
            return redirect('vulnerabilities:vulnerability_detail', pk=pk)

        return submit

    return decorate


@action('vulnerabilities.assign', AssignForm)
def vulnerability_assign(pk, actor, assigned_to, assigned_team):
    workflow.assign(pk, actor, user=assigned_to, team=assigned_team)


@action('vulnerabilities.triage', StatusForm)
def vulnerability_update_status(pk, actor, status, reason, risk_accepted_until):
    workflow.transition(pk, status, actor, reason=reason, until=risk_accepted_until)


@action('vulnerabilities.retest', RetestForm)
def vulnerability_retest(pk, actor, result, note):
    workflow.record_retest(pk, actor, result, note)


@action('vulnerabilities.triage')
def vulnerability_close(pk, actor):
    workflow.transition(pk, 'closed', actor)


@action('vulnerabilities.reopen', ReasonForm)
def vulnerability_reopen(pk, actor, reason):
    workflow.transition(pk, 'reopened', actor, reason=reason)


reopen_bug = vulnerability_reopen


@action('vulnerabilities.work', ResolveForm)
def resolve_bug(pk, actor, resolution_note, retest):
    workflow.resolve(pk, actor, resolution_note, retest=retest)


@action('vulnerabilities.work')
def mark_in_progress(pk, actor):
    workflow.transition(pk, 'in_progress', actor)
