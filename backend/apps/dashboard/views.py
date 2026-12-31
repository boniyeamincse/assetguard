from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.assets.selectors.assets import visible_assets
from apps.vulnerabilities.selectors.vulnerabilities import dashboard_counts, visible_vulnerabilities


@login_required
def dashboard(request):
    assets = visible_assets(request.user)
    context = {
        'total_assets': assets.count(),
        **dashboard_counts(request.user),
        'recent_vulnerabilities': visible_vulnerabilities(request.user)[:10],
        'top_risky_assets': assets[:5],
    }

    return render(request, 'dashboard/dashboard.html', context)
