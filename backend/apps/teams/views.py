from contextlib import contextmanager

from django.contrib import messages
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from core.pagination import DEFAULT_PAGE_SIZE
from core.permissions import can, may_grant
from core.permissions.views import PermissionMixin, RecordPermissionMixin, get_permitted, permission_required

from . import services
from .forms import AddMembersForm, RoleInTeamForm, TeamCreateForm, TeamForm
from .models import Membership, Team


class TeamListView(PermissionMixin, ListView):
    permission = 'teams.view'
    model = Team
    template_name = 'teams/team_list.html'
    context_object_name = 'teams'
    paginate_by = DEFAULT_PAGE_SIZE

    def get_queryset(self):
        queryset = Team.objects.allowed(self.request.user, 'teams.view').order_by('-created_at')
        queryset = queryset.annotate(people=Count('memberships'))
        search = self.request.GET.get('search', '')
        team_type = self.request.GET.get('type', '')
        status = self.request.GET.get('status', '')

        if search:
            queryset = queryset.filter(team_name__icontains=search)
        if team_type:
            queryset = queryset.filter(team_type=team_type)
        if status:
            queryset = queryset.filter(status=status)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context['editable'] = set(Team.objects.allowed(user, 'teams.manage').values_list('pk', flat=True))
        context['deletable'] = set(Team.objects.allowed(user, 'teams.delete').values_list('pk', flat=True))
        context['team_types'] = Team.TEAM_TYPE_CHOICES
        context['statuses'] = Team.STATUS_CHOICES
        context['current_search'] = self.request.GET.get('search', '')
        context['current_type'] = self.request.GET.get('type', '')
        context['current_status'] = self.request.GET.get('status', '')
        return context


class TeamDetailView(RecordPermissionMixin, DetailView):
    permission = visible = 'teams.view'
    model = Team
    template_name = 'teams/team_detail.html'
    context_object_name = 'team'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user, team = self.request.user, self.object
        memberships = list(team.memberships.select_related('user__role', 'role'))
        if can(user, 'teams.manage', team):
            for membership in memberships:
                if may_grant(user, membership.role, team):
                    membership.role_form = RoleInTeamForm(actor=user, team=team, initial={'role': membership.role_id})
            context['add_form'] = AddMembersForm(actor=user, team=team)
        context['memberships'] = memberships
        return context


class TeamFormMixin:
    model = Team
    template_name = 'teams/team_form.html'

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'actor': self.request.user}

    def form_valid(self, form):
        self.object = self.save(form.cleaned_data)
        messages.success(self.request, f'Team {self.object.team_name} saved.')
        return redirect('teams:team_detail', pk=self.object.pk)


class TeamCreateView(TeamFormMixin, PermissionMixin, CreateView):
    permission = 'teams.create'
    form_class = TeamCreateForm

    def save(self, details):
        return services.create_team(actor=self.request.user, **details)


class TeamUpdateView(TeamFormMixin, RecordPermissionMixin, UpdateView):
    permission = 'teams.manage'
    visible = 'teams.view'
    form_class = TeamForm

    def save(self, details):
        return services.update_team(actor=self.request.user, team_id=self.kwargs['pk'], changes=details)


class TeamDeleteView(RecordPermissionMixin, DeleteView):
    permission = 'teams.delete'
    visible = 'teams.view'
    model = Team
    template_name = 'teams/team_confirm_delete.html'
    success_url = reverse_lazy('teams:team_list')

    def form_valid(self, form):
        services.delete_team(actor=self.request.user, team_id=self.object.pk)
        messages.success(self.request, f'Team {self.object.team_name} deleted successfully!')
        return redirect(self.success_url)


def _managed_team(request, pk):
    return get_permitted(Team.objects, request.user, 'teams.manage', visible='teams.view', pk=pk)


@contextmanager
def _missing_is_404():
    try:
        yield
    except Membership.DoesNotExist as error:
        raise Http404 from error


def _to_members(team):
    return redirect(f'{reverse("teams:team_detail", args=[team.pk])}#members')


@permission_required('teams.manage')
@require_POST
def add_team_members(request, pk):
    team = _managed_team(request, pk)
    form = AddMembersForm(request.POST, actor=request.user, team=team)
    if form.is_valid():
        added = services.add_members(actor=request.user, team_id=team.pk, **form.cleaned_data)
        messages.success(request, f'{len(added)} added to {team.team_name}.')
    else:
        messages.error(request, 'Choose at least one person and a role.')
    return _to_members(team)


@permission_required('teams.manage')
@require_POST
def change_member_role(request, pk, user_id):
    team = _managed_team(request, pk)
    form = RoleInTeamForm(request.POST, actor=request.user, team=team)
    if form.is_valid():
        with _missing_is_404():
            services.change_member_role(actor=request.user, team_id=team.pk, user_id=user_id, **form.cleaned_data)
        messages.success(request, 'Team role changed.')
    else:
        messages.error(request, 'Choose a role you may give.')
    return _to_members(team)


@permission_required('teams.manage')
@require_POST
def remove_team_member(request, pk, user_id):
    team = _managed_team(request, pk)
    with _missing_is_404():
        membership = services.remove_member(actor=request.user, team_id=team.pk, user_id=user_id)
    messages.success(request, f'{membership.user.get_full_name()} removed from {team.team_name}.')
    return redirect('teams:team_list') if membership.user == request.user else _to_members(team)
