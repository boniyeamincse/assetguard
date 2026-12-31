"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from pathlib import Path

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='dashboard:dashboard'), name='home'),
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('dashboard/', include('apps.dashboard.urls')),
    path('teams/', include('apps.teams.urls')),
    path('assets/', include('apps.assets.urls')),
    path('targets/', include('apps.targets.urls')),
    path('vulnerabilities/', include('apps.vulnerabilities.urls')),
    path('notifications/', include('apps.notifications.urls')),
    path('settings/', include('apps.settings.urls')),
    path('reports/', include('apps.reports.urls')),
    path('audit/', include('apps.audit.urls')),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL + 'profile_pictures/', document_root=Path(settings.MEDIA_ROOT) / 'profile_pictures'
    )
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
