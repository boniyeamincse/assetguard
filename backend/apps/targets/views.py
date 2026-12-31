from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, FormView, ListView, UpdateView

from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions import can
from core.permissions.views import PermissionMixin, RecordPermissionMixin, permission_required

from . import services
from .forms import ApprovalForm, ExclusionForm, ImportForm, ReasonForm, TargetForm
from .models import MAX_SPEED, Exclusion, Target
from .selectors import STATUS_FILTERS, search_targets, visible_targets
from .services.importing import COLUMNS, MAX_ROWS


class TargetListView(PermissionMixin, ListView):
    permission = 'targets.view'
    template_name = 'targets/target_list.html'
    context_object_name = 'targets'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        return search_targets(
            self.request.user, self.request.GET.get('search', '').strip(), self.request.GET.get('status', '')
        )

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), 'statuses': STATUS_FILTERS}


def _detail_context(user, target, **forms):
    """The target page. ``forms`` replaces a blank form with one that has errors."""
    approves, own = can(user, 'targets.approve'), target.is_own(user)
    context = {
        'target': target,
        'exclusions': target.exclusions.all(),
        'edits': can(user, 'targets.add'),
        'approves': approves and (user.is_super_admin() or not own),
        'decides': approves,
        'own': own,
        'exclusion_form': ExclusionForm(),
        'approval_form': ApprovalForm(),
        'reject_form': ReasonForm(auto_id='reject_%s'),
        'revoke_form': ReasonForm(auto_id='revoke_%s'),
    }
    return context | forms


class TargetDetailView(RecordPermissionMixin, DetailView):
    permission = visible = 'targets.view'
    model = Target
    template_name = 'targets/target_detail.html'
    context_object_name = 'target'

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), **_detail_context(self.request.user, self.object)}


class TargetFormMixin:
    model = Target
    form_class = TargetForm
    template_name = 'targets/target_form.html'

    def form_valid(self, form):
        try:
            target = self.save(form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        waiting = target.approval_status == Target.Approval.PENDING
        messages.success(self.request, f'Target {target} saved.' + (' It is waiting for approval.' if waiting else ''))
        return redirect('targets:target_detail', pk=target.pk)


class TargetCreateView(TargetFormMixin, PermissionMixin, CreateView):
    permission = 'targets.add'

    def save(self, details):
        return services.create_target(actor=self.request.user, **details)


class TargetUpdateView(TargetFormMixin, RecordPermissionMixin, UpdateView):
    permission = 'targets.add'
    visible = 'targets.view'

    def save(self, details):
        return services.update_target(actor=self.request.user, target_id=self.kwargs['pk'], **details)


class TargetImportView(PermissionMixin, FormView):
    permission = 'targets.add'
    form_class = ImportForm
    template_name = 'targets/target_import.html'
    extra_context = {'columns': COLUMNS, 'max_rows': MAX_ROWS, 'max_speed': MAX_SPEED}

    def form_valid(self, form):
        upload = form.cleaned_data['file']
        try:
            targets = services.import_targets(
                actor=self.request.user, data=upload.read(services.importing.MAX_BYTES + 1)
            )
        except services.ImportFailed as error:
            return self.render_to_response(self.get_context_data(form=form, problems=error.errors))
        messages.success(self.request, f'{len(targets)} targets added. They are waiting for approval.')
        return redirect('targets:target_list')


def _act(request, pk, name, form, service, done):
    """Run one action from the target page. A form with errors is shown on the same page."""
    target = get_object_or_404(visible_targets(request.user), pk=pk)
    if form.is_valid():
        try:
            service(actor=request.user, target_id=pk, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, done)
            return redirect('targets:target_detail', pk=pk)
    return render(
        request, 'targets/target_detail.html', _detail_context(request.user, target, **{name: form}), status=422
    )


def _act_without_form(request, pk, action, done):
    target = get_object_or_404(visible_targets(request.user), pk=pk)
    try:
        action()
    except ValidationError as error:
        messages.error(request, ' '.join(error.messages))
    else:
        messages.success(request, done)
    return redirect('targets:target_detail', pk=target.pk)


@permission_required('targets.approve')
@require_POST
def target_approve(request, pk):
    return _act(request, pk, 'approval_form', ApprovalForm(request.POST), services.approve_target, 'Target approved.')


@permission_required('targets.approve')
@require_POST
def target_reject(request, pk):
    form = ReasonForm(request.POST, auto_id='reject_%s')
    return _act(request, pk, 'reject_form', form, services.reject_target, 'Target rejected.')


@permission_required('targets.approve')
@require_POST
def target_revoke(request, pk):
    form = ReasonForm(request.POST, auto_id='revoke_%s')
    return _act(request, pk, 'revoke_form', form, services.revoke_target, 'Approval withdrawn.')


@permission_required('targets.add')
@require_POST
def target_request_approval(request, pk):
    def action():
        services.request_approval(actor=request.user, target_id=pk)

    return _act_without_form(request, pk, action, 'Approval requested.')


@permission_required('targets.add')
@require_POST
def exclusion_add(request, pk):
    form = ExclusionForm(request.POST)
    return _act(request, pk, 'exclusion_form', form, services.add_exclusion, 'Exclusion added.')


@permission_required('targets.add')
@require_POST
def exclusion_remove(request, pk, exclusion_id):
    def action():
        try:
            services.remove_exclusion(actor=request.user, target_id=pk, exclusion_id=exclusion_id)
        except Exclusion.DoesNotExist as error:
            raise Http404 from error

    return _act_without_form(request, pk, action, 'Exclusion removed. The target needs approval again.')
