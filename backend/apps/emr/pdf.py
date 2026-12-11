from typing import Any
from xml.sax.saxutils import escape

from django.apps import apps as django_apps

from apps.billing.pdf import _resolve_hospital_header
from apps.common.pdf import build_hospital_pdf_document, format_ist_datetime
from apps.opd.models import Encounter, EncounterStatus


def _cell(value: str) -> str:
    """XML-escape cell content for ReportLab Paragraph and preserve line breaks."""
    return escape(value or "").replace("\n", "<br/>")


def _patient_age_sex(patient, ref_dt=None) -> str:
    age_val = getattr(patient, "age_years_estimate", None)
    dob = getattr(patient, "date_of_birth", None)
    if age_val is None and dob is not None and ref_dt is not None:
        ref_day = ref_dt.date()
        age_val = ref_day.year - dob.year - (
            (ref_day.month, ref_day.day) < (dob.month, dob.day)
        )
    sex = getattr(patient, "sex_at_registration", None) or "—"
    return f"{age_val if age_val is not None else '—'} yrs / {sex}"


def _format_note_content(content: Any) -> str:
    if not isinstance(content, dict):
        return ""
    parts = [
        f"{k.replace('_', ' ').title()}: {v.strip()}"
        for k, v in content.items()
        if isinstance(v, str) and v.strip()
    ]
    return " | ".join(parts)


def render_emr_discharge_summary_pdf(encounter: Encounter) -> bytes:
    """Render an A4 ReportLab Discharge / Final Clinical Summary PDF for an Encounter."""
    from .models import ClinicalDiagnosis, ClinicalNote, NoteStatus, PatientAllergy

    patient = encounter.patient
    hospital_name, hospital_lines = _resolve_hospital_header(patient.hospital)

    notes = list(
        ClinicalNote.objects.filter(encounter=encounter)
        .exclude(note_status=NoteStatus.SUPERSEDED)
        .prefetch_related("versions")
        .select_related("finalized_by")
        .order_by("created_at", "id")
    )
    discharge_notes = [n for n in notes if n.note_type == "discharge"]
    has_draft_note = any(n.note_status == NoteStatus.DRAFT for n in notes)
    is_draft_doc = encounter.status != EncounterStatus.COMPLETED or has_draft_note
    watermark_text = "DRAFT" if is_draft_doc else None
    doc_title = (
        "DRAFT CLINICAL & DISCHARGE SUMMARY"
        if is_draft_doc
        else "DISCHARGE & CLINICAL SUMMARY"
    )

    doctor_label = encounter.doctor.display_name if encounter.doctor_id else "Unassigned"
    doc_reg = (
        encounter.doctor.registration_number
        if encounter.doctor_id and encounter.doctor.registration_number
        else "—"
    )

    metadata_rows: list[tuple[str, str]] = [
        ("Encounter Number", escape(encounter.encounter_number)),
        ("Encounter Status", escape(encounter.status.upper())),
        ("Department", escape(encounter.department.name)),
        ("Attending Clinician", escape(f"{doctor_label} ({doc_reg})")),
        ("Patient Name", escape(patient.full_name)),
        ("Patient UHID", escape(patient.uhid)),
        ("Age / Sex", escape(_patient_age_sex(patient, encounter.started_at or encounter.created_at))),
        ("Visit Type", escape(encounter.visit_type)),
        ("Started At (IST)", escape(format_ist_datetime(encounter.started_at))),
        ("Completed At (IST)", escape(format_ist_datetime(encounter.completed_at))),
    ]

    sections: list[tuple[str, str]] = [
        ("Presenting Complaint", encounter.reason.strip() or "Not recorded")
    ]

    allergies = list(
        PatientAllergy.objects.filter(patient=patient, status="active").order_by("-created_at")[:15]
    )
    sections.append(
        (
            "Active Allergies",
            "; ".join(
                f"{a.substance}" + (f" ({a.severity})" if a.severity else "")
                for a in allergies
            )
            if allergies
            else "No active allergies recorded",
        )
    )

    diagnoses = list(
        ClinicalDiagnosis.objects.filter(encounter=encounter, status="active").order_by(
            "-is_primary", "-recorded_at"
        )
    )
    sections.append(
        (
            "Final / Active Diagnoses",
            "; ".join(
                f"{'[Primary] ' if d.is_primary else ''}{d.diagnosis_text}"
                + (f" [{d.diagnosis_code}]" if d.diagnosis_code else "")
                for d in diagnoses
            )
            if diagnoses
            else "No active diagnosis recorded",
        )
    )

    display_notes = discharge_notes or notes
    if display_notes:
        note_lines: list[str] = []
        for n in display_notes:
            latest = max(
                n.versions.all(), key=lambda v: v.version_number, default=None
            )
            content_str = _format_note_content(latest.content if latest else None)
            if content_str:
                note_lines.append(
                    f"[{n.note_type.upper()} • {n.note_status} v{n.current_version}] {content_str}"
                )
        if note_lines:
            sections.append(("Clinical Course & Notes", "\n".join(note_lines)))

    if django_apps.is_installed("apps.nursing"):
        NursingAssessment = django_apps.get_model("nursing", "NursingAssessment")
        latest_vitals = (
            NursingAssessment.objects.filter(encounter=encounter, status="completed")
            .order_by("-completed_at", "-created_at")
            .first()
        )
        if latest_vitals is not None:
            bp = (
                f"{latest_vitals.systolic_bp_mmhg or '—'}/{latest_vitals.diastolic_bp_mmhg or '—'} mmHg"
                if (
                    latest_vitals.systolic_bp_mmhg is not None
                    or latest_vitals.diastolic_bp_mmhg is not None
                )
                else "—"
            )
            sections.append(
                (
                    "Recorded Vitals",
                    f"Temp: {latest_vitals.temperature_c or '—'} °C | "
                    f"Pulse: {latest_vitals.pulse_bpm or '—'} bpm | "
                    f"RR: {latest_vitals.respiratory_rate or '—'} | "
                    f"BP: {bp} | SpO2: {latest_vitals.spo2_percent or '—'}%",
                )
            )

    if django_apps.is_installed("apps.prescriptions"):
        Prescription = django_apps.get_model("prescriptions", "Prescription")
        rx_list = list(
            Prescription.objects.filter(encounter=encounter, status="finalized")
            .prefetch_related("items")
            .order_by("created_at")
        )
        if rx_list:
            rx_lines: list[str] = []
            for rx in rx_list:
                meds = ", ".join(
                    f"{it.medicine_name_snapshot} {it.dose} {it.dose_unit} {it.frequency} x {it.duration} {it.duration_unit}"
                    for it in rx.items.all().order_by("line_number")
                )
                rx_lines.append(f"{rx.prescription_number}: {meds or 'No line items'}")
            sections.append(("Discharge Medications (Rx)", "\n".join(rx_lines)))

    if django_apps.is_installed("apps.laboratory"):
        LabReport = django_apps.get_model("laboratory", "LabReport")
        lab_reports = list(
            LabReport.objects.select_related("order")
            .filter(
                order__encounter=encounter,
                released_at__isnull=False,
                status__in=("released", "corrected"),
            )
            .order_by("-released_at")[:10]
        )
        if lab_reports:
            sections.append(
                (
                    "Released Lab Reports",
                    ", ".join(f"{r.report_number} ({r.status})" for r in lab_reports),
                )
            )

    if django_apps.is_installed("apps.radiology"):
        ImagingReportVersion = django_apps.get_model("radiology", "ImagingReportVersion")
        rad_versions = list(
            ImagingReportVersion.objects.select_related("report__order__procedure")
            .filter(
                report__order__encounter=encounter,
                released_at__isnull=False,
                status="released",
            )
            .order_by("-released_at")[:10]
        )
        if rad_versions:
            sections.append(
                (
                    "Released Radiology",
                    "\n".join(
                        f"{rv.report.report_number} ({rv.report.order.procedure.name}): {rv.impression or rv.findings}"
                        for rv in rad_versions
                    ),
                )
            )

    referrals = list(
        encounter.referrals.exclude(status="cancelled")
        .select_related("target_department", "target_doctor", "target_doctor__user")
        .order_by("created_at")
    )
    if referrals:
        ref_lines: list[str] = []
        for ref in referrals:
            target = (
                ref.target_doctor.display_name
                if ref.target_doctor_id
                else (
                    ref.target_department.name
                    if ref.target_department_id
                    else f"{ref.external_specialist_name} ({ref.external_facility_name})".strip()
                )
            )
            ref_lines.append(f"{ref.referral_number} -> {target}: {ref.reason}")
        sections.append(("Specialist Referrals", "\n".join(ref_lines)))

    adm_rec = (
        encounter.admission_recommendations.exclude(status="cancelled")
        .select_related("recommended_department")
        .order_by("-created_at")
        .first()
    )
    if adm_rec is not None:
        sections.append(
            (
                "Admission Advice",
                f"{adm_rec.recommendation_number} ({adm_rec.admission_type}/{adm_rec.preferred_ward_type}) "
                f"-> {adm_rec.recommended_department.name}: {adm_rec.provisional_diagnosis}",
            )
        )

    plan = getattr(encounter, "follow_up_plan", None)
    if plan is not None and plan.status != "cancelled":
        dept_note = (
            f" ({plan.follow_up_department.name})"
            if plan.follow_up_department_id
            else ""
        )
        fu_text = f"{plan.follow_up_date.isoformat()}{dept_note}: {plan.instructions}"
        if plan.warning_signs.strip():
            fu_text = f"{fu_text} | Red-flag warnings: {plan.warning_signs.strip()}"
        sections.append(("Follow-Up & Warning Signs", fu_text))
    elif encounter.follow_up.strip():
        sections.append(("Follow-Up Instructions", encounter.follow_up.strip()))

    table_rows = [[_cell(label), _cell(val)] for label, val in sections]
    return build_hospital_pdf_document(
        hospital_name=escape(hospital_name),
        hospital_lines=[escape(line) for line in hospital_lines],
        document_title=doc_title,
        document_number=escape(encounter.encounter_number),
        metadata_rows=metadata_rows,
        table_headers=["Clinical Section", "Documented Summary"],
        table_rows=table_rows,
        col_widths_mm=[44.0, 134.0],
        summary_rows=[],
        notes=[
            escape(
                f"Authoritative FR-EMR summary for encounter {encounter.encounter_number}. "
                "Report immediately to Emergency if red-flag symptoms occur."
            )
        ],
        watermark_text=watermark_text,
    )


def render_emr_patient_record_pdf(patient, *, timeline_data: dict[str, Any]) -> bytes:
    """Render an A4 ReportLab longitudinal Patient Clinical Record PDF from timeline payload."""
    hospital_name, hospital_lines = _resolve_hospital_header(patient.hospital)
    allergies = timeline_data.get("allergies") or []
    encounters = timeline_data.get("encounters") or []
    follow_ups = timeline_data.get("follow_up_history") or []
    referrals = timeline_data.get("referrals") or []

    metadata_rows: list[tuple[str, str]] = [
        ("Patient Name", escape(patient.full_name)),
        ("Patient UHID", escape(patient.uhid)),
        ("Age / Sex", escape(_patient_age_sex(patient))),
        ("Identity Status", escape(str(patient.identity_status).upper())),
        ("Encounters Included", str(len(encounters))),
        ("Active Allergies Flag", "YES" if timeline_data.get("has_active_allergies") else "No"),
    ]

    rows: list[tuple[str, str]] = []
    if allergies:
        rows.append(
            (
                "Allergies",
                "; ".join(
                    f"{a.substance} ({a.status}" + (f", {a.severity}" if a.severity else "") + ")"
                    for a in allergies
                ),
            )
        )
    else:
        rows.append(("Allergies", "No allergies documented"))

    for enc in encounters:
        diag_str = "; ".join(
            d.diagnosis_text + (f" [{d.diagnosis_code}]" if d.diagnosis_code else "")
            for d in enc.get("diagnoses", [])
        ) or "None"
        notes_str = "; ".join(
            f"{n.note_type} ({n.note_status} v{n.current_version})"
            for n in enc.get("clinical_notes", [])
        ) or "None"
        detail = (
            f"Dept: {enc.get('department_name')} | Clinician: {enc.get('doctor_name') or 'Unassigned'} | "
            f"Status: {enc.get('status')}\n"
            f"Complaint: {enc.get('reason') or '—'}\n"
            f"Diagnoses: {diag_str}\n"
            f"Clinical Notes: {notes_str}"
        )
        if enc.get("follow_up"):
            detail = f"{detail}\nFollow-up: {enc.get('follow_up')}"
        rows.append((f"{enc.get('encounter_number')}", detail))

    if follow_ups:
        rows.append(
            (
                "Structured Follow-Ups",
                "\n".join(
                    f"{f['follow_up_date']} ({f.get('follow_up_department_name') or 'OPD'}): {f['instructions']}"
                    for f in follow_ups
                ),
            )
        )

    if referrals:
        rows.append(
            (
                "Specialist Referrals",
                "\n".join(
                    f"{r['referral_number']} [{r['status']}] -> "
                    f"{r.get('target_doctor_name') or r.get('target_department_name') or r.get('external_facility_name')}: {r['reason']}"
                    for r in referrals
                ),
            )
        )

    lab_feed = timeline_data.get("laboratory_integration", {}).get("items", [])
    if lab_feed:
        rows.append(
            (
                "Released Lab Reports",
                ", ".join(f"{r['report_number']} ({r['status']})" for r in lab_feed[:15]),
            )
        )

    rad_feed = timeline_data.get("radiology_integration", {}).get("items", [])
    if rad_feed:
        rows.append(
            (
                "Released Radiology",
                "\n".join(f"{r['report_number']} ({r['procedure']}): {r.get('impression') or ''}" for r in rad_feed[:15]),
            )
        )

    table_rows = [[_cell(k), _cell(v)] for k, v in rows]
    return build_hospital_pdf_document(
        hospital_name=escape(hospital_name),
        hospital_lines=[escape(line) for line in hospital_lines],
        document_title="LONGITUDINAL PATIENT CLINICAL RECORD",
        document_number=escape(patient.uhid),
        metadata_rows=metadata_rows,
        table_headers=["Record Section", "Clinical Summary"],
        table_rows=table_rows,
        col_widths_mm=[42.0, 136.0],
        summary_rows=[],
        notes=[
            escape(
                f"Authorized FR-EMR longitudinal record for {patient.uhid}. Scope limited to caller clinical access."
            )
        ],
    )
