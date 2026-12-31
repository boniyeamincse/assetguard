from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.assets.models import Asset
from apps.vulnerabilities.models import Vulnerability
from apps.vulnerabilities.selectors.vulnerabilities import dashboard_counts


@login_required
def dashboard(request):
    context = {
        'total_assets': Asset.objects.count(),
        **dashboard_counts(),
        'recent_vulnerabilities': Vulnerability.objects.all()[:10],
        'top_risky_assets': Asset.objects.all()[:5],
    }

    return render(request, 'dashboard/dashboard.html', context)
