from .profile import ChangePasswordView, profile
from .roles import RoleCreateView, RoleDeleteView, RoleListView, RoleUpdateView
from .users import (
    UserActivateView,
    UserCreateView,
    UserDeactivateView,
    UserDeleteView,
    UserDetailView,
    UserListView,
    UserResetPasswordView,
    UserUpdateView,
)

__all__ = [
    'ChangePasswordView',
    'RoleCreateView',
    'RoleDeleteView',
    'RoleListView',
    'RoleUpdateView',
    'UserActivateView',
    'UserCreateView',
    'UserDeactivateView',
    'UserDeleteView',
    'UserDetailView',
    'UserListView',
    'UserResetPasswordView',
    'UserUpdateView',
    'profile',
]
