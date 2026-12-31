from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, UpdateView, View
from django.views.generic.detail import SingleObjectMixin

from apps.assets.forms import AssetForm, MergeForm
from apps.assets.models import Asset
from apps.assets.selectors.assets import visible_assets, with_vulnerabilities
from apps.assets.selectors.risk import asset_risk
from apps.assets.services import delete_asset, merge_assets, retire_asset, save_asset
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
        assets = super().get_queryset().prefetch_related('addresses__services')
        return with_vulnerabilities(assets, self.request.user, self.team)

    def get_context_data(self, **kwargs):
        merged_into = Asset.objects.allowed(self.request.user, 'assets.view').filter(pk=self.object.merged_into_id)
        context = {'merged_into': merged_into.first()}
        return {**super().get_context_data(**kwargs), **asset_risk(self.object, self.team), **context}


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

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), 'has_history': self.object.vulnerabilities.exists()}

    def form_valid(self, form):
        try:
            delete_asset(self.request.user, self.object.pk)
        except ValidationError as error:
            messages.error(self.request, error.message)
            return redirect('assets:asset_delete', pk=self.object.pk)
        messages.success(self.request, f'Asset {self.object.asset_code} deleted.')
        return redirect(self.success_url)


class AssetRetireView(RecordPermissionMixin, SingleObjectMixin, View):
    permission = 'assets.retire'
    visible = 'assets.view'
    model = Asset
    http_method_names = ['post']

    def post(self, request, *args, **kwargs):
        asset = self.get_object()
        retire_asset(request.user, asset.pk)
        messages.success(request, f'Asset {asset.asset_code} retired. Its vulnerabilities are kept.')
        return redirect('assets:asset_detail', pk=asset.pk)


class AssetMergeView(RecordPermissionMixin, SingleObjectMixin, FormView):
    """The asset in the address is retired; the chosen one is kept."""

    permission = 'assets.retire'
    visible = 'assets.view'
    model = Asset
    form_class = MergeForm
    template_name = 'assets/asset_merge.html'

    def get_queryset(self):
        return super().get_queryset().filter(merged_into=None)

    def dispatch(self, request, *args, **kwargs):
        self.object = self.get_object() if request.user.is_authenticated else None
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user, 'source': self.object}

    def form_valid(self, form):
        try:
            target = merge_assets(
                actor=self.request.user, source_id=self.object.pk, target_id=form.cleaned_data['target'].pk
            )
        except ValidationError as error:  # another person changed one of them in the meantime
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f'{self.object.asset_code} was merged into {target.asset_code}.')
        return redirect('assets:asset_detail', pk=target.pk)
