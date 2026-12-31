from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView, View

from apps.accounts.forms import UserCreationForm, UserUpdateForm
from apps.accounts.selectors.roles import account_roles
from apps.accounts.selectors.users import search_users
from apps.accounts.services.users import create_user, delete_user, may_manage, reset_password, update_user
from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions.views import PermissionMixin

User = get_user_model()


class UserPermissionMixin(PermissionMixin):
    permission = 'users.manage'


class ManagedUserMixin(UserPermissionMixin):
    """For pages that change one user. Nobody opens them for someone with more access than they have (ACC-8)."""

    def get_object(self, queryset=None):
        user = super().get_object(queryset)
        if not may_manage(self.request.user, user):
            raise PermissionDenied
        return user


class RoleChoiceViewMixin:
    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}


class UserListView(UserPermissionMixin, ListView):
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        params = self.request.GET
        return search_users(
            search=params.get('search', ''),
            role=params.get('role', ''),
            active=params.get('active', ''),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['roles'] = account_roles()
        context['current_search'] = self.request.GET.get('search', '')
        context['current_role'] = self.request.GET.get('role', '')
        filters = self.request.GET.copy()
        filters.pop('page', None)
        context['filters'] = filters.urlencode()
        context['current_active'] = self.request.GET.get('active', '')
        return context


class UserDetailView(UserPermissionMixin, DetailView):
    model = User
    template_name = 'accounts/user_detail.html'
    context_object_name = 'user_obj'

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            memberships=self.object.memberships.select_related('team', 'role'),
            manageable=may_manage(self.request.user, self.object),
            **kwargs,
        )


class UserCreateView(RoleChoiceViewMixin, UserPermissionMixin, CreateView):
    model = User
    form_class = UserCreationForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')

    def form_valid(self, form):
        details = {
            name: form.cleaned_data[name] for name in form.cleaned_data if name not in ('password1', 'password2')
        }
        user = create_user(actor=self.request.user, password=form.cleaned_data['password1'], **details)
        messages.success(self.request, f'User {user.get_full_name()} created successfully!')
        return redirect('accounts:user_detail', pk=user.pk)


class UserUpdateView(RoleChoiceViewMixin, ManagedUserMixin, UpdateView):
    model = User
    form_class = UserUpdateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')

    def form_valid(self, form):
        try:
            user = update_user(actor=self.request.user, user_id=form.instance.pk, changes=form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f'User {user.get_full_name()} updated successfully!')
        return redirect(self.success_url)


class UserDeleteView(ManagedUserMixin, DeleteView):
    model = User
    template_name = 'accounts/user_confirm_delete.html'
    success_url = reverse_lazy('accounts:user_list')

    def form_valid(self, form):
        try:
            delete_user(actor=self.request.user, user_id=self.object.pk)
        except ValidationError as error:
            messages.error(self.request, error.message)
            return redirect('accounts:user_detail', pk=self.object.pk)
        messages.success(self.request, f'User {self.object.get_full_name()} deleted successfully!')
        return redirect(self.success_url)


class UserActionView(UserPermissionMixin, View):
    """A button on the user page. Only POST changes data."""

    http_method_names = ['post']

    def post(self, request, pk):
        return self.run(request, get_object_or_404(User, pk=pk))


class UserActivateView(UserActionView):
    def run(self, request, user):
        update_user(actor=request.user, user_id=user.pk, changes={'is_active': True})
        messages.success(request, f'User {user.get_full_name()} activated.')
        return redirect('accounts:user_detail', pk=user.pk)


class UserDeactivateView(UserActionView):
    def run(self, request, user):
        try:
            update_user(actor=request.user, user_id=user.pk, changes={'is_active': False})
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            messages.success(request, f'User {user.get_full_name()} deactivated.')
        return redirect('accounts:user_detail', pk=user.pk)


@method_decorator(never_cache, name='dispatch')
class UserResetPasswordView(UserActionView):
    def run(self, request, user):
        if user == request.user:
            return redirect('accounts:change_password')
        password = reset_password(actor=request.user, user_id=user.pk)
        return render(request, 'accounts/user_password_reset.html', {'user_obj': user, 'password': password})
