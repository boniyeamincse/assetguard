from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.assets.forms import AssetForm
from apps.assets.models import Asset
from apps.assets.selectors.assets import visible_assets, with_vulnerabilities
from apps.assets.selectors.risk import asset_risk
from apps.assets.services.assets import delete_asset, save_asset
from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions.views import PermissionMixin, RecordPermissionMixin, allowed_ids


class AssetListView(PermissionMixin, ListView):
    permission = 'assets.view'
    template_name = 'assets/asset_list.html'
    context_object_name = 'assets'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        return visible_assets(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['editable'] = allowed_ids(context['assets'], self.request.user, 'assets.edit')
        context['deletable'] = allowed_ids(context['assets'], self.request.user, 'assets.retire')
        return context


class AssetDetailView(RecordPermissionMixin, DetailView):
    permission = visible = 'assets.view'
    model = Asset
    template_name = 'assets/asset_detail.html'
    context_object_name = 'asset'

    def get_queryset(self):
        team = self.request.GET.get('team', '')
        self.team = team if team.isascii() and team.isdecimal() and len(team) <= 18 else None
        return with_vulnerabilities(super().get_queryset(), self.request.user, self.team)

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), **asset_risk(self.object, self.team)}


class AssetFormMixin:
    model = Asset
    form_class = AssetForm
    template_name = 'assets/asset_form.html'
    success_url = reverse_lazy('assets:asset_list')

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}

    def form_valid(self, form):
        self.object = save_asset(self.request.user, form)
        return redirect(self.get_success_url())


class AssetCreateView(AssetFormMixin, PermissionMixin, CreateView):
    permission = 'assets.add'


class AssetUpdateView(AssetFormMixin, RecordPermissionMixin, UpdateView):
    permission = 'assets.edit'
    visible = 'assets.view'


class AssetDeleteView(RecordPermissionMixin, DeleteView):
    permission = 'assets.retire'
    visible = 'assets.view'
    model = Asset
    template_name = 'assets/asset_confirm_delete.html'
    success_url = reverse_lazy('assets:asset_list')

    def form_valid(self, form):
        delete_asset(self.request.user, self.object.pk)
        messages.success(self.request, f'Asset {self.object.asset_code} deleted.')
        return redirect(self.success_url)
