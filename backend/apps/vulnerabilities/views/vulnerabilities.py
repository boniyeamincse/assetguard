from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.assets.models import Asset
from apps.assets.selectors.risk import risk_sum
from apps.vulnerabilities.forms import AssetVulnerabilityForm, VulnerabilityForm
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.selectors.assignment import assignable_teams, assignable_users
from apps.vulnerabilities.selectors.overview import AGES, drill_down
from apps.vulnerabilities.selectors.vulnerabilities import available_actions, list_vulnerabilities
from apps.vulnerabilities.services.records import save_vulnerability
from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions import can
from core.permissions.views import PermissionMixin, RecordPermissionMixin, allowed_ids, get_permitted


class VulnerabilityListView(PermissionMixin, ListView):
    permission = 'vulnerabilities.view'
    template_name = 'vulnerabilities/vulnerability_list.html'
    context_object_name = 'vulnerabilities'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        items = list_vulnerabilities(self.request.GET.get('filter', 'all'), self.request.user)
        return drill_down(items, self.request.user, self.request.GET)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['age_label'] = {k: label for k, label, *_ in AGES}.get(self.request.GET.get('age'))
        if self.request.GET.get('asset') and self.request.GET.get('filter') == 'open':
            context['risk_score'] = self.object_list.aggregate(score=risk_sum())['score']
        context['editable'] = allowed_ids(context['vulnerabilities'], self.request.user, 'vulnerabilities.triage')
        return context


class VulnerabilityDetailView(RecordPermissionMixin, DetailView):
    permission = visible = 'vulnerabilities.view'
    model = Vulnerability
    template_name = 'vulnerabilities/vulnerability_detail.html'
    context_object_name = 'vulnerability'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        actions = available_actions(self.object, self.request.user)
        context['actions'] = actions - {'assigned'}
        if 'assigned' in actions or (
            self.object.status == 'assigned' and can(self.request.user, 'vulnerabilities.assign', self.object)
        ):
            context['assignable_users'] = assignable_users(self.request.user)
            context['assignable_teams'] = assignable_teams(self.request.user)
        return context


class VulnerabilityFormMixin:
    model = Vulnerability
    form_class = VulnerabilityForm
    template_name = 'vulnerabilities/vulnerability_form.html'
    success_url = reverse_lazy('vulnerabilities:vulnerability_list')

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}

    def form_valid(self, form):
        self.object = save_vulnerability(self.request.user, form)
        return redirect(self.get_success_url())


class VulnerabilityCreateView(VulnerabilityFormMixin, PermissionMixin, CreateView):
    permission = 'vulnerabilities.report'


class AssetVulnerabilityCreateView(VulnerabilityCreateView):
    """Report a vulnerability from the page of its asset."""

    form_class = AssetVulnerabilityForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.asset = get_permitted(
                Asset.objects, request.user, self.permission, visible='assets.view', pk=kwargs['asset_id']
            )
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {**super().get_initial(), 'asset': self.asset}

    def form_valid(self, form):
        form.instance.asset = self.asset  # whatever the hidden field says
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('assets:asset_detail', args=[self.asset.pk])


class VulnerabilityUpdateView(VulnerabilityFormMixin, RecordPermissionMixin, UpdateView):
    permission = 'vulnerabilities.triage'
    visible = 'vulnerabilities.view'

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        # A ModelForm saves the entire instance. Read under lock so an edit
        # cannot put back a status that changed while the form was open.
        self.queryset = Vulnerability.objects.select_for_update()
        return super().post(request, *args, **kwargs)
