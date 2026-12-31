from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.accounts.forms import RoleForm
from apps.accounts.models import Role
from apps.accounts.selectors.roles import roles_with_use
from apps.accounts.services.roles import create_role, delete_role, update_role
from core.permissions import may_grant
from core.permissions.views import PermissionMixin


class RolePageMixin(PermissionMixin):
    permission = 'roles.manage'
    model = Role
    success_url = reverse_lazy('accounts:role_list')


class RoleFormMixin(RolePageMixin):
    form_class = RoleForm
    template_name = 'accounts/role_form.html'

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}

    def form_valid(self, form):
        try:
            role = self.save(form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error.messages)
            return self.form_invalid(form)
        messages.success(self.request, f'Role {role.name} saved.')
        return redirect(self.success_url)


class ChangeableRoleMixin:
    def get_object(self, queryset=None):
        role = super().get_object(queryset)
        if role.is_super_admin or not may_grant(self.request.user, role):
            raise PermissionDenied
        return role


class RoleListView(RolePageMixin, ListView):
    template_name = 'accounts/role_list.html'

    def get_context_data(self, **kwargs):
        roles = list(roles_with_use())
        for role in roles:
            role.changeable = not role.is_super_admin and may_grant(self.request.user, role)
        groups = [(kind, [role for role in roles if role.kind == kind]) for kind in Role.Kind]
        return super().get_context_data(groups=groups, **kwargs)


class RoleCreateView(RoleFormMixin, CreateView):
    def get_form_kwargs(self):
        kind = self.kwargs['kind']
        if kind not in Role.Kind.values:
            raise Http404
        return {**super().get_form_kwargs(), 'instance': Role(kind=kind)}

    def save(self, details):
        return create_role(actor=self.request.user, kind=self.kwargs['kind'], **details)


class RoleUpdateView(ChangeableRoleMixin, RoleFormMixin, UpdateView):
    def save(self, details):
        return update_role(actor=self.request.user, code=self.kwargs['pk'], **details)


class RoleDeleteView(ChangeableRoleMixin, RolePageMixin, DeleteView):
    template_name = 'accounts/role_confirm_delete.html'

    def form_valid(self, form):
        try:
            delete_role(actor=self.request.user, code=self.object.pk)
        except ValidationError as error:
            messages.error(self.request, error.message)
        else:
            messages.success(self.request, f'Role {self.object.name} deleted.')
        return redirect(self.success_url)
