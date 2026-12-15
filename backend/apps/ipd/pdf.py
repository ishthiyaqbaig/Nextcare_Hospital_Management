from xml.sax.saxutils import escape

from apps.billing.pdf import _resolve_hospital_header
from apps.common.pdf import build_hospital_pdf_document, format_ist_datetime

from .models import Admission, AdmissionStatus


def render_ipd_discharge_summary_pdf(admission: Admission) -> bytes:
    """Render an authorized A4 ReportLab Inpatient Discharge Summary PDF."""
    patient = admission.patient
    hospital_name, hospital_lines = _resolve_hospital_header(admission.hospital)
    dsum = getattr(admission, "discharge_summary", None)

    watermark_text: str | None = None
    doc_title = "INPATIENT DISCHARGE SUMMARY"
    doc_num = admission.admission_number
    if dsum is not None and dsum.is_finalized and admission.status == AdmissionStatus.DISCHARGED:
        doc_num = dsum.summary_number
    else:
        watermark_text = "DRAFT"
        doc_title = "PROVISIONAL INPATIENT SUMMARY"

    bed_label = (
        f"{admission.current_bed.bed_code} ({admission.current_bed.ward.name})"
        if admission.current_bed_id
        else ("Bed Exception Approved" if admission.bed_exception_approved else "Released")
    )

    metadata_rows: list[tuple[str, str]] = [
        ("Admission Number", escape(admission.admission_number)),
        ("Summary Number", escape(dsum.summary_number if dsum else "PROVISIONAL")),
        ("Admission Status", escape(admission.status.upper())),
        ("Department", escape(admission.department.name)),
        ("Attending Doctor", escape(admission.attending_doctor.display_name)),
        ("Patient Name", escape(patient.full_name)),
        ("Patient UHID", escape(patient.uhid)),
        ("Admitted At (IST)", escape(format_ist_datetime(admission.admitted_at))),
        ("Discharged At (IST)", escape(format_ist_datetime(admission.discharged_at))),
        ("Current / Last Bed", escape(bed_label)),
        ("Payer / Pre-Auth", escape(f"{admission.insurance_payer_category} ({admission.insurance_preauth_status})")),
    ]

    summary_rows: list[tuple[str, str]] = [
        ("Provisional Diagnosis", escape(admission.provisional_diagnosis)),
        (
            "Final Diagnosis",
            escape(dsum.final_diagnosis if dsum else "Pending final discharge summary"),
        ),
        (
            "Hospital Course",
            escape(dsum.hospital_course if dsum else admission.clinical_summary or "In progress"),
        ),
        (
            "Procedures Performed",
            escape(dsum.procedures_performed if dsum and dsum.procedures_performed else "None recorded"),
        ),
        (
            "Discharge Medications",
            escape(
                dsum.discharge_medications_note
                if dsum and dsum.discharge_medications_note
                else "See attached prescription / orders"
            ),
        ),
        (
            "Follow-Up Instructions",
            escape(
                dsum.follow_up_instructions
                if dsum and dsum.follow_up_instructions
                else "Follow up in OPD as advised"
            ),
        ),
    ]

    recent_notes = list(admission.progress_notes.order_by("-recorded_at")[:10])
    table_headers = ["Time (IST)", "Type", "Clinical Assessment & Plan"]
    table_rows = [
        [
            escape(format_ist_datetime(note.recorded_at)),
            escape(note.note_type),
            escape(f"{note.assessment} | Plan: {note.plan or '—'}"[:240]),
        ]
        for note in recent_notes
    ] or [["—", "—", "No inpatient progress notes recorded yet."]]

    notes = [
        f"Discharge Type: {dsum.discharge_type if dsum else 'Pending'} | Condition: {dsum.condition_at_discharge if dsum else 'Under Inpatient Care'}",
        "Generated from authoritative NextCare FR-IPD clinical & bed records.",
    ]

    return build_hospital_pdf_document(
        hospital_name=hospital_name,
        hospital_lines=hospital_lines,
        document_title=doc_title,
        document_number=doc_num,
        metadata_rows=metadata_rows,
        table_headers=table_headers,
        table_rows=table_rows,
        col_widths_mm=[38, 32, 108],
        summary_rows=summary_rows,
        notes=notes,
        watermark_text=watermark_text,
    )
