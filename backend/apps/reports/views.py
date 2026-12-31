import csv

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.assets.selectors.assets import visible_assets
from apps.audit.services import record
from apps.reports.pdf import report_pdf
from apps.teams.models import Team
from apps.vulnerabilities.selectors.vulnerabilities import overdue, visible_vulnerabilities
from core.permissions.views import permission_required
from core.utilities.csv import csv_text


@permission_required('reports.create')
def reports_index(request):
    return render(request, 'reports/reports_index.html')


@permission_required('reports.create')
def asset_report(request):
    assets = visible_assets(request.user)
    context = {'assets': assets}
    return render(request, 'reports/asset_report.html', context)


@permission_required('reports.create')
def vulnerability_report(request):
    vulnerabilities = visible_vulnerabilities(request.user)
    context = {'vulnerabilities': vulnerabilities}
    return render(request, 'reports/vulnerability_report.html', context)


@permission_required('reports.create')
def team_report(request):
    teams = Team.objects.allowed(request.user, 'teams.view').with_member_count()
    context = {'teams': teams}
    return render(request, 'reports/team_report.html', context)


@permission_required('reports.create')
def overdue_report(request):
    overdue_vulnerabilities = overdue(request.user)
    context = {'vulnerabilities': overdue_vulnerabilities}
    return render(request, 'reports/overdue_report.html', context)


@permission_required('reports.create')
def export_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="vulnerabilities.csv"'

    writer = csv.writer(response)
    writer.writerow(['Code', 'Title', 'Asset', 'Severity', 'Status', 'Assigned To', 'Created At'])

    vulnerabilities = visible_vulnerabilities(request.user)
    for vuln in vulnerabilities:
        row = (
            vuln.vulnerability_code,
            vuln.title,
            vuln.asset.asset_name,
            vuln.severity,
            vuln.status,
            vuln.assigned_to.get_full_name() if vuln.assigned_to else '',
            vuln.created_at,
        )
        writer.writerow(map(csv_text, row))

    record(request.user, 'report.exported', label='Vulnerabilities CSV')
    return response


@permission_required('reports.create')
def export_reports(request):
    assets = visible_assets(request.user)
    vulnerabilities = visible_vulnerabilities(request.user)
    context = {
        'assets': assets,
        'total_vulnerabilities': vulnerabilities.count(),
        'now': timezone.now(),
    }
    return render(request, 'reports/export_reports.html', context)


@permission_required('reports.create')
def export_asset_report_pdf(request):
    assets = visible_assets(request.user)
    vulns = visible_vulnerabilities(request.user)
    asset_id = request.GET.get('asset_id')
    asset = None
    if asset_id:
        if not asset_id.isdecimal() or len(asset_id) > 19:
            raise Http404
        asset = assets.filter(pk=asset_id).first()
        if asset is None:
            raise Http404
        assets = [asset]
        vulns = vulns.filter(asset=asset)

    response = report_pdf(vulns, assets=assets)
    record(request.user, 'report.exported', asset, label=f'Asset PDF {asset.asset_code}' if asset else 'Assets PDF')
    return response


@permission_required('reports.create')
def export_vulnerability_report_pdf(request):
    response = report_pdf(visible_vulnerabilities(request.user))
    record(request.user, 'report.exported', label='Vulnerabilities PDF')
    return response
