import csv
from io import BytesIO

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.assets.selectors.assets import visible_assets
from apps.audit.services import record
from apps.teams.models import Team
from apps.vulnerabilities.selectors.vulnerabilities import overdue, visible_vulnerabilities
from core.permissions.views import permission_required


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
    teams = Team.objects.allowed(request.user, 'teams.view')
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
        writer.writerow(
            [
                vuln.vulnerability_code,
                vuln.title,
                vuln.asset.asset_name,
                vuln.severity,
                vuln.status,
                vuln.assigned_to.get_full_name() if vuln.assigned_to else '',
                vuln.created_at,
            ]
        )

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
    if asset_id:
        if not asset_id.isdecimal() or not assets.filter(pk=asset_id).exists():
            raise Http404
        assets, vulns = assets.filter(pk=asset_id), vulns.filter(asset_id=asset_id)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="asset_report_{timezone.localtime().strftime("%Y%m%d")}.pdf"'
    )

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5 * inch, bottomMargin=0.5 * inch)
    elements = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#0f172a'),
        spaceAfter=30,
        fontName='Helvetica-Bold',
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#3b82f6'),
        spaceAfter=12,
        fontName='Helvetica-Bold',
    )

    # Title
    elements.append(Paragraph('Asset Report', title_style))
    elements.append(Paragraph(f'Generated on {timezone.localtime().strftime("%B %d, %Y")}', styles['Normal']))
    elements.append(Spacer(1, 0.3 * inch))

    # Assets Section

    elements.append(Paragraph(f'Assets: {assets.count()}', heading_style))

    asset_data = [['Code', 'Name', 'Type', 'Criticality', 'Vulnerabilities']]
    asset_data.extend(
        [
            asset.asset_code,
            asset.asset_name,
            asset.get_asset_type_display(),
            asset.get_criticality_display(),
            str(asset.get_vulnerability_count()),
        ]
        for asset in assets
    )

    asset_table = Table(asset_data, colWidths=[1.2 * inch, 2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch])
    asset_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3b82f6')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f1f5f9')]),
            ]
        )
    )
    elements.append(asset_table)
    elements.append(Spacer(1, 0.3 * inch))

    # Vulnerabilities Section
    elements.append(PageBreak())
    elements.append(Paragraph(f'Vulnerabilities: {vulns.count()}', heading_style))

    vuln_data = [['Code', 'Title', 'Severity', 'Status', 'Assigned To']]
    vuln_data.extend(
        [
            vuln.vulnerability_code,
            vuln.title[:30],
            vuln.get_severity_display(),
            vuln.get_status_display(),
            vuln.assigned_to.get_full_name() if vuln.assigned_to else 'Unassigned',
        ]
        for vuln in vulns
    )

    vuln_table = Table(vuln_data, colWidths=[1 * inch, 2.5 * inch, 1 * inch, 1.2 * inch, 1.3 * inch])
    vuln_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ef4444')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fee2e2')]),
            ]
        )
    )
    elements.append(vuln_table)

    doc.build(elements)
    buffer.seek(0)
    response.write(buffer.getvalue())
    buffer.close()

    asset = assets.first() if asset_id else None
    record(request.user, 'report.exported', asset, label=f'Asset PDF {asset.asset_code}' if asset else 'Assets PDF')
    return response


@permission_required('reports.create')
def export_vulnerability_report_pdf(request):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="vulnerability_report_{timezone.localtime().strftime("%Y%m%d")}.pdf"'
    )

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5 * inch, bottomMargin=0.5 * inch)
    elements = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#0f172a'),
        spaceAfter=30,
        fontName='Helvetica-Bold',
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#ef4444'),
        spaceAfter=12,
        fontName='Helvetica-Bold',
    )

    # Title
    elements.append(Paragraph('Vulnerability Report', title_style))
    elements.append(Paragraph(f'Generated on {timezone.localtime().strftime("%B %d, %Y")}', styles['Normal']))
    elements.append(Spacer(1, 0.3 * inch))

    vulns = visible_vulnerabilities(request.user)
    elements.append(Paragraph(f'Total Vulnerabilities: {vulns.count()}', heading_style))

    vuln_data = [['Code', 'Title', 'Asset', 'Severity', 'Status', 'Assigned']]
    vuln_data.extend(
        [
            vuln.vulnerability_code,
            vuln.title[:25],
            vuln.asset.asset_code,
            vuln.get_severity_display(),
            vuln.get_status_display(),
            vuln.assigned_to.get_full_name()[:15] if vuln.assigned_to else 'No',
        ]
        for vuln in vulns
    )

    vuln_table = Table(vuln_data, colWidths=[0.9 * inch, 2.2 * inch, 0.9 * inch, 0.9 * inch, 1 * inch, 1.1 * inch])
    vuln_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ef4444')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fee2e2')]),
            ]
        )
    )
    elements.append(vuln_table)

    doc.build(elements)
    buffer.seek(0)
    response.write(buffer.getvalue())
    buffer.close()

    record(request.user, 'report.exported', label='Vulnerabilities PDF')
    return response
