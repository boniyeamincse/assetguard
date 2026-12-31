from .profile import ChangePasswordView, profile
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
