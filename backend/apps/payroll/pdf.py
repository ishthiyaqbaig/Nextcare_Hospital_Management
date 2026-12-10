from apps.common.pdf import build_hospital_pdf_document

from .models import PayrollEmployeeRecord, PayrollRunStatus


def render_payslip_pdf(record: PayrollEmployeeRecord) -> bytes:
    """Render an A4 ReportLab PDF payslip for a PayrollEmployeeRecord."""
    emp = record.employee
    period = record.period
    run = record.payroll_run

    table_rows: list[list[str]] = []
    for code, amt in sorted(record.earnings_breakdown.items()):
        table_rows.append([code, "Earning", f"INR {amt}", "—"])
    for code, amt in sorted(record.deductions_breakdown.items()):
        table_rows.append([code, "Deduction", "—", f"INR {amt}"])
    if not table_rows:
        table_rows.append(["NONE", "Info", "INR 0.00", "INR 0.00"])

    watermark = None
    if run.status not in {
        PayrollRunStatus.APPROVED,
        PayrollRunStatus.PARTIALLY_PAID,
        PayrollRunStatus.PAID,
        PayrollRunStatus.CLOSED,
    }:
        watermark = "DRAFT PAYSLIP"

    return build_hospital_pdf_document(
        hospital_name="Lakshmi Kishore Super Speciality Hospital (LKSH)",
        hospital_lines=[
            "NextCare Hospital Management & ERP — Payroll Division",
            f"Payroll Period: {period.name} ({period.start_date} to {period.end_date})",
        ],
        document_title="EMPLOYEE PAYSLIP",
        document_number=record.payslip_number,
        metadata_rows=[
            ("Employee Code", emp.employee_code),
            ("Employee Name", emp.full_name),
            ("Department", emp.department.name if emp.department else "—"),
            ("Designation", emp.designation.name if emp.designation else "—"),
            ("Payable / Working Days", f"{record.payable_days} / {record.working_days}"),
            ("Payroll Run", f"{run.run_number} ({run.status})"),
        ],
        table_headers=["Component", "Category", "Earnings", "Deductions"],
        table_rows=table_rows,
        col_widths_mm=[64.0, 34.0, 40.0, 40.0],
        summary_rows=[
            ("Gross Earnings", f"INR {record.gross_earnings}"),
            ("Total Deductions", f"INR {record.total_deductions}"),
            ("Net Pay", f"INR {record.net_pay}"),
        ],
        notes=[
            "This is a system-generated payslip from NextCare FR-PRL.",
            f"Payment Status: {'PAID' if record.is_paid else 'PENDING DISBURSEMENT'}",
        ],
        watermark_text=watermark,
    )
