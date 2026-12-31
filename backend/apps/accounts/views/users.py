import csv

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView, View

from apps.accounts.extensions import new_user_sections
from apps.accounts.forms import BulkUserForm, UserCreationForm, UserUpdateForm
from apps.accounts.selectors.roles import account_roles
from apps.accounts.selectors.users import STATES, count_users, departments, search_users
from apps.accounts.services.password_links import send_password_link
from apps.accounts.services.users import (
    change_many,
    create_user,
    delete_user,
    may_manage,
    reset_password,
    sign_out_user,
    update_user,
)
from apps.audit.services import record
from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions.views import PermissionMixin

User = get_user_model()


class UserPermissionMixin(PermissionMixin):
    permission = 'users.manage'


class ManagedUserMixin(UserPermissionMixin):
    """For pages that change one user. Nobody opens them for someone with more access than they have (ACC-8)."""

    context_object_name = 'user_obj'  # the default, "user", would replace the signed-in user in the page header

    def get_object(self, queryset=None):
        user = super().get_object(queryset)
        if not may_manage(self.request.user, user):
            raise PermissionDenied
        return user


class RoleChoiceViewMixin:
    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}


def filtered_users(params):
    names = ('search', 'role', 'active', 'department')
    return search_users(**{name: params.get(name, '') for name in names})


class UserListView(UserPermissionMixin, ListView):
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        return filtered_users(self.request.GET)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for person in context['users']:
            person.manageable = may_manage(self.request.user, person)
        context['roles'] = account_roles()
        context['departments'] = departments()
        context['counts'] = count_users()
        context['states'] = STATES.items()
        context['bulk_form'] = BulkUserForm(actor=self.request.user)
        context['current_department'] = self.request.GET.get('department', '')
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


def _send_link(request, user):
    try:
        send_password_link(actor=request.user, user_id=user.pk)
    except ValidationError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, f'A link to choose a password was sent to {user.email}. It works for 24 hours.')


class UserCreateView(RoleChoiceViewMixin, UserPermissionMixin, CreateView):
    model = User
    form_class = UserCreationForm
    template_name = 'accounts/user_form.html'
    success_url = reverse_lazy('accounts:user_list')

    def get_context_data(self, **kwargs):
        kwargs.setdefault('sections', self.get_sections())
        return super().get_context_data(**kwargs)

    def get_sections(self, data=None):
        sections = [section(data, actor=self.request.user) for section in new_user_sections]
        return [section for section in sections if section.is_useful()]

    def post(self, request, *args, **kwargs):
        self.object = None
        form, sections = self.get_form(), self.get_sections(request.POST)
        valid = [part.is_valid() for part in (form, *sections)]  # all of them, to show every error at once
        if not all(valid):
            return self.render_to_response(self.get_context_data(form=form, sections=sections))
        user = self.save(form, sections)
        messages.success(request, f'User {user.get_full_name()} created successfully!')
        if form.cleaned_data.get('invite'):
            _send_link(request, user)
        return redirect('accounts:user_detail', pk=user.pk)

    @transaction.atomic
    def save(self, form, sections):
        details = {
            name: form.cleaned_data[name]
            for name in form.cleaned_data
            if name not in ('invite', 'password1', 'password2')
        }
        user = create_user(actor=self.request.user, password=form.cleaned_data['password1'], **details)
        for section in sections:
            section.save(self.request.user, user)
        return user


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


class UserSendLinkView(UserActionView):
    def run(self, request, user):
        _send_link(request, user)
        return redirect('accounts:user_detail', pk=user.pk)


class UserSignOutView(UserActionView):
    def run(self, request, user):
        sign_out_user(actor=request.user, user_id=user.pk)
        messages.success(request, f'User {user.get_full_name()} is signed out everywhere.')
        return redirect('accounts:user_detail', pk=user.pk)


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


class UserBulkView(UserPermissionMixin, View):
    """One action for the users ticked on the list. Returns to the list with the same filters."""

    http_method_names = ['post']

    def post(self, request):
        form = BulkUserForm(request.POST, actor=request.user)
        if form.is_valid():
            self.run(form.cleaned_data)
        else:
            for errors in form.errors.values():
                messages.error(request, errors[0])
        filters = request.GET.urlencode()
        return redirect(reverse('accounts:user_list') + (f'?{filters}' if filters else ''))

    def run(self, data):
        actor = self.request.user
        changes = {
            'activate': {'is_active': True},
            'deactivate': {'is_active': False},
            'change_role': {'role': data['role']},
        }.get(data['action'])

        def change(user_id):
            if changes is None:
                sign_out_user(actor=actor, user_id=user_id)
            else:
                update_user(actor=actor, user_id=user_id, changes=changes)

        done, refused = change_many(actor=actor, users=data['users'], change=change)
        if done:
            messages.success(self.request, f'{BulkUserForm.ACTIONS[data["action"]].removesuffix(" to")}: {done} done.')
        for username, reason in refused.items():
            messages.error(self.request, f'{username} was not changed. {reason}')


def _csv_text(value):
    """Text that a spreadsheet does not run as a formula."""
    text = str(value)
    return f"'{text}" if text.startswith(('=', '+', '-', '@', '\t', '\r')) else text


class UserExportView(UserPermissionMixin, View):
    """The users of the list, with the same filters, as a CSV file."""

    http_method_names = ['get']

    def get(self, request):
        record(request.user, 'user.exported')
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="users.csv"'
        writer = csv.writer(response)
        writer.writerow(
            ['Username', 'First name', 'Last name', 'Email', 'Role', 'Teams', 'Department', 'Designation', 'Phone']
            + ['Active', 'Access ends on', 'Last sign-in', 'Created']
        )
        for user in filtered_users(request.GET):
            teams = ', '.join(f'{item.team.team_name} ({item.role.name})' for item in user.memberships.all())
            details = [user.username, user.first_name, user.last_name, user.email, user.role.name, teams]
            details += [user.department, user.designation, user.phone]
            last_login = user.last_login.isoformat(timespec='minutes') if user.last_login else 'Never'
            writer.writerow(
                [_csv_text(value) for value in details]
                + [
                    'Yes' if user.is_active and not user.has_expired else 'No',
                    user.expires_on or '',
                    last_login,
                    user.created_at.date().isoformat(),
                ]
            )
        return response
