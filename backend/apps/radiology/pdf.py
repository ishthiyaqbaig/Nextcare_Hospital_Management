from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def render_imaging_report_pdf(report, version):
    """Private clinical PDF; callers must enforce release authorization first."""
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    order, patient = report.order, report.order.patient
    story = [
        Paragraph(escape(report.hospital.hospital_name), styles["Title"]),
        Paragraph("RADIOLOGY REPORT", styles["Heading2"]),
        Spacer(1, 5 * mm),
    ]
    rows = [
        ["Report", escape(report.report_number), "Version", str(version.version)],
        [
            "Patient",
            escape(f"{patient.first_name} {patient.last_name}"),
            "UHID",
            escape(patient.uhid),
        ],
        [
            "Order",
            escape(order.order_number),
            "Procedure",
            escape(order.procedure.name),
        ],
        [
            "Status",
            escape(version.status),
            "Approved",
            escape(
                version.approved_at.isoformat()
                if version.approved_at
                else "Not approved"
            ),
        ],
    ]
    table = Table(rows, colWidths=[28 * mm, 62 * mm, 28 * mm, 52 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("BACKGROUND", (2, 0), (2, -1), colors.whitesmoke),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    for label, value in [
        ("Clinical indication", order.clinical_indication),
        ("Technique", version.technique),
        ("Findings", version.findings),
        ("Impression", version.impression),
        ("Recommendations", version.recommendations),
    ]:
        story.extend(
            [
                Paragraph(f"<b>{escape(label)}</b>", styles["Heading3"]),
                Paragraph(
                    escape(value or "—").replace("\n", "<br/>"), styles["BodyText"]
                ),
                Spacer(1, 3 * mm),
            ]
        )
    doc.build(story)
    return buffer.getvalue()
