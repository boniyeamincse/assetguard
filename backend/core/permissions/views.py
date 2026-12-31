"""Permission checks for views. Every view with a permission names it in ``permission``."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404

from .policy import require


def permission_required(code):
    """For function views: sign-in, then the permission."""

    def decorate(view):
        @login_required
        @wraps(view)
        def checked(request, *args, **kwargs):
            require(request.user, code)
            return view(request, *args, **kwargs)

        checked.permission = code
        return checked

    return decorate


def get_permitted(queryset, user, code, *, visible, **lookup):
    """The record, or 404 when the user may not see it and 403 when they may see it but not do this (ACC-3)."""
    record = get_object_or_404(queryset.allowed(user, visible), **lookup)
    require(user, code, record)
    return record


def allowed_ids(records, user, code):
    """The ids of those records on a list page for which to show an action."""
    ids = [record.pk for record in records]
    return (
        set(type(records[0]).objects.allowed(user, code).filter(pk__in=ids).values_list('pk', flat=True))
        if ids
        else set()
    )


class PermissionMixin(LoginRequiredMixin):
    permission = None

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            require(request.user, self.permission)
        return super().dispatch(request, *args, **kwargs)


class RecordPermissionMixin(PermissionMixin):
    """For views of one record. ``visible`` is the permission that lets a user know the record exists."""

    visible = None

    def get_queryset(self):
        return super().get_queryset().allowed(self.request.user, self.visible)

    def get_object(self, queryset=None):
        record = super().get_object(queryset)
        require(self.request.user, self.permission, record)
        return record
