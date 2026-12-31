from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import SignInForm

app_name = 'accounts'

urlpatterns = [
    path(
        'login/',
        LoginView.as_view(
            template_name='accounts/login.html',
            authentication_form=SignInForm,
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    path('logout/', LogoutView.as_view(next_page='accounts:login'), name='logout'),
    path('forgot-password/', views.ForgotPasswordView.as_view(), name='forgot_password'),
    path('forgot-password/sent/', views.ForgotPasswordSentView.as_view(), name='forgot_password_sent'),
    path('choose-password/<uidb64>/<token>/', views.ChoosePasswordView.as_view(), name='choose_password'),
    path('profile/', views.profile, name='profile'),
    path('change-password/', views.ChangePasswordView.as_view(), name='change_password'),
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/create/', views.UserCreateView.as_view(), name='user_create'),
    path('users/bulk/', views.UserBulkView.as_view(), name='user_bulk'),
    path('users/export/', views.UserExportView.as_view(), name='user_export'),
    path('users/<int:pk>/', views.UserDetailView.as_view(), name='user_detail'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_edit'),
    path('users/<int:pk>/delete/', views.UserDeleteView.as_view(), name='user_delete'),
    path('users/<int:pk>/activate/', views.UserActivateView.as_view(), name='user_activate'),
    path('users/<int:pk>/deactivate/', views.UserDeactivateView.as_view(), name='user_deactivate'),
    path('users/<int:pk>/send-link/', views.UserSendLinkView.as_view(), name='user_send_link'),
    path('users/<int:pk>/sign-out/', views.UserSignOutView.as_view(), name='user_sign_out'),
    path('users/<int:pk>/reset-password/', views.UserResetPasswordView.as_view(), name='user_reset_password'),
    path('roles/', views.RoleListView.as_view(), name='role_list'),
    path('roles/create/<str:kind>/', views.RoleCreateView.as_view(), name='role_create'),
    path('roles/<slug:pk>/edit/', views.RoleUpdateView.as_view(), name='role_edit'),
    path('roles/<slug:pk>/delete/', views.RoleDeleteView.as_view(), name='role_delete'),
]
