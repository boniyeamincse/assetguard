"""Build both report downloads from records already scoped to the viewer."""

from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _table(headers, rows, widths, color):
    cell = ParagraphStyle('Cell', fontSize=9, leading=12)
    data = [headers]
    data.extend([Paragraph(escape(str(value)), cell) for value in row] for row in rows)
    return Table(
        data,
        colWidths=widths,
        repeatRows=1,
        style=TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(color)),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f1f5f9')]),
                ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#cbd5e1')),
            ]
        ),
    )


def _asset_table(assets):
    rows = (
        (
            item.asset_code,
            item.asset_name,
            item.get_asset_type_display(),
            item.get_criticality_display(),
            item.get_vulnerability_count(),
        )
        for item in assets
    )
    return _table(['Code', 'Name', 'Type', 'Criticality', 'Vulnerabilities'], rows, [96, 156, 94, 82, 98], '#2563eb')


def _vulnerability_table(vulnerabilities, *, include_asset):
    headers = ['Code', 'Title', 'Severity', 'Status', 'Assigned To']
    widths = [100, 166, 66, 90, 104]
    if include_asset:
        headers.insert(2, 'Asset')
        widths = [94, 106, 88, 60, 92, 86]
    rows = []
    for item in vulnerabilities:
        row = [
            item.vulnerability_code,
            item.title,
            item.get_severity_display(),
            item.get_status_display(),
            item.assigned_to.get_full_name() if item.assigned_to else 'Unassigned',
        ]
        if include_asset:
            row.insert(2, item.asset.asset_code)
        rows.append(row)
    return _table(headers, rows, widths, '#b91c1c')


def report_pdf(vulnerabilities, *, assets=None):
    kind = 'asset' if assets is not None else 'vulnerability'
    title = f'{kind.title()} Report'
    now = timezone.localtime()
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles['Title']),
        Paragraph(f'Generated on {now:%B %d, %Y}', styles['Normal']),
        Spacer(1, 18),
    ]
    if assets is not None:
        elements.extend([Paragraph(f'Assets: {len(assets)}', styles['Heading2']), _asset_table(assets), PageBreak()])
    elements.append(Paragraph(f'Vulnerabilities: {len(vulnerabilities)}', styles['Heading2']))
    elements.append(_vulnerability_table(vulnerabilities, include_asset=assets is None))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        title=title,
        pagesize=letter,
        leftMargin=inch / 2,
        rightMargin=inch / 2,
        topMargin=inch / 2,
        bottomMargin=inch / 2,
    )
    doc.build(elements)
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{kind}_report_{now:%Y%m%d}.pdf"'
    return response
