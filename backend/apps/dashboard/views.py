from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .selectors import overview


@login_required
def dashboard(request):
    return render(request, 'dashboard/dashboard.html', overview(request.user, request.GET))
