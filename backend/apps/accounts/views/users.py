from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.accounts.forms import UserCreationForm, UserUpdateForm
from apps.accounts.selectors.users import search_users
from apps.accounts.services.users import set_user_active
from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions import SuperAdminRequiredMixin

User = get_user_model()


class UserListView(LoginRequiredMixin, SuperAdminRequiredMixin, ListView):
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        params = self.request.GET
        return search_users(
            search=params.get('search', ''),
            role=params.get('role', ''),
            status=params.get('status', ''),
            active=params.get('active', ''),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['role_choices'] = User.ROLE_CHOICES
        context['status_choices'] = User.STATUS_CHOICES
        context['current_search'] = self.request.GET.get('search', '')
        context['current_role'] = self.request.GET.get('role', '')
        context['current_status'] = self.request.GET.get('status', '')
        context['current_active'] = self.request.GET.get('active', '')
        return context


class UserDetailView(LoginRequiredMixin, SuperAdminRequiredMixin, DetailView):
    model = User
    template_name = 'accounts/user_detail.html'
    context_object_name = 'user_obj'


class UserCreateView(LoginRequiredMixin, SuperAdminRequiredMixin, CreateView):
    model = User
    form_class = UserCreationForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'User {form.instance.get_full_name()} created successfully!')
        return response


class UserUpdateView(LoginRequiredMixin, SuperAdminRequiredMixin, UpdateView):
    model = User
    form_class = UserUpdateForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'User {form.instance.get_full_name()} updated successfully!')
        return response


class UserDeleteView(LoginRequiredMixin, SuperAdminRequiredMixin, DeleteView):
    model = User
    template_name = 'accounts/user_confirm_delete.html'
    success_url = reverse_lazy('accounts:user_list')

    def delete(self, request, *args, **kwargs):
        user = self.get_object()
        response = super().delete(request, *args, **kwargs)
        messages.success(request, f'User {user.get_full_name()} deleted successfully!')
        return response


@login_required
def user_activate(request, pk):
    if not request.user.is_super_admin():
        return redirect('dashboard:dashboard')

    user = get_object_or_404(User, pk=pk)
    set_user_active(user, True)
    messages.success(request, f'User {user.get_full_name()} activated.')
    return redirect('accounts:user_detail', pk=pk)


@login_required
def user_deactivate(request, pk):
    if not request.user.is_super_admin():
        return redirect('dashboard:dashboard')

    user = get_object_or_404(User, pk=pk)
    set_user_active(user, False)
    messages.success(request, f'User {user.get_full_name()} deactivated.')
    return redirect('accounts:user_detail', pk=pk)
