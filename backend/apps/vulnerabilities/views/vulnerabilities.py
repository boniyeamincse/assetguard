from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.selectors.users import active_users
from apps.notifications.services import notify_critical_bug_created
from apps.teams.models import Team
from apps.vulnerabilities.forms import VULNERABILITY_FIELDS, AssetVulnerabilityForm
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.selectors.vulnerabilities import list_vulnerabilities
from core.pagination import DEFAULT_PAGE_SIZE


class VulnerabilityListView(LoginRequiredMixin, ListView):
    model = Vulnerability
    template_name = 'vulnerabilities/vulnerability_list.html'
    context_object_name = 'vulnerabilities'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        return list_vulnerabilities(self.request.GET.get('filter', 'all'), self.request.user)


class VulnerabilityDetailView(LoginRequiredMixin, DetailView):
    model = Vulnerability
    template_name = 'vulnerabilities/vulnerability_detail.html'
    context_object_name = 'vulnerability'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['users'] = active_users()
        context['teams'] = Team.objects.all().order_by('team_name')
        return context


class VulnerabilityCreateView(LoginRequiredMixin, CreateView):
    model = Vulnerability
    template_name = 'vulnerabilities/vulnerability_form.html'
    fields = VULNERABILITY_FIELDS
    success_url = reverse_lazy('vulnerabilities:vulnerability_list')

    def form_valid(self, form):
        form.instance.reported_by = self.request.user
        form.instance.status = 'new'
        response = super().form_valid(form)

        # Notify if critical bug is created
        if form.instance.severity == 'critical':
            notify_critical_bug_created(form.instance, self.request.user)

        return response


class AssetVulnerabilityCreateView(LoginRequiredMixin, CreateView):
    model = Vulnerability
    template_name = 'vulnerabilities/vulnerability_form.html'
    form_class = AssetVulnerabilityForm

    def get_initial(self):
        initial = super().get_initial()
        initial['asset'] = self.kwargs.get('asset_id')
        return initial

    def form_valid(self, form):
        form.instance.reported_by = self.request.user
        form.instance.status = 'new'
        # ensure the asset is strictly set to the URL kwarg
        form.instance.asset_id = self.kwargs.get('asset_id')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('assets:asset_detail', kwargs={'pk': self.kwargs.get('asset_id')})


class VulnerabilityUpdateView(LoginRequiredMixin, UpdateView):
    model = Vulnerability
    template_name = 'vulnerabilities/vulnerability_form.html'
    fields = VULNERABILITY_FIELDS
    success_url = reverse_lazy('vulnerabilities:vulnerability_list')
