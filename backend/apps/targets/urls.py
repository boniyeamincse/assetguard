from django.urls import path

from . import views

app_name = 'targets'

urlpatterns = [
    path('', views.TargetListView.as_view(), name='target_list'),
    path('add/', views.TargetCreateView.as_view(), name='target_create'),
    path('import/', views.TargetImportView.as_view(), name='target_import'),
    path('<int:pk>/', views.TargetDetailView.as_view(), name='target_detail'),
    path('<int:pk>/edit/', views.TargetUpdateView.as_view(), name='target_edit'),
    path('<int:pk>/approve/', views.target_approve, name='target_approve'),
    path('<int:pk>/reject/', views.target_reject, name='target_reject'),
    path('<int:pk>/withdraw/', views.target_revoke, name='target_revoke'),
    path('<int:pk>/request-approval/', views.target_request_approval, name='target_request_approval'),
    path('<int:pk>/exclusions/add/', views.exclusion_add, name='exclusion_add'),
    path('<int:pk>/exclusions/<int:exclusion_id>/remove/', views.exclusion_remove, name='exclusion_remove'),
]
