from django.urls import path

from . import views

app_name = 'teams'

urlpatterns = [
    path('', views.TeamListView.as_view(), name='team_list'),
    path('create/', views.TeamCreateView.as_view(), name='team_create'),
    path('<int:pk>/', views.TeamDetailView.as_view(), name='team_detail'),
    path('<int:pk>/edit/', views.TeamUpdateView.as_view(), name='team_edit'),
    path('<int:pk>/delete/', views.TeamDeleteView.as_view(), name='team_delete'),
    path('<int:pk>/members/add/', views.add_team_members, name='add_members'),
    path('<int:pk>/members/<int:user_id>/role/', views.change_member_role, name='change_member_role'),
    path('<int:pk>/members/<int:user_id>/remove/', views.remove_team_member, name='remove_member'),
]
