from xml.sax.saxutils import escape

from django.apps import apps as django_apps

from apps.billing.pdf import _resolve_hospital_header
from apps.common.pdf import build_hospital_pdf_document, format_ist_datetime

from .models import CertificateStatus, Encounter, EncounterStatus, OpdMedicalCertificate


def _cell(value: str) -> str:
    """XML-escape cell content for ReportLab Paragraph and preserve line breaks."""
    return escape(value or "").replace("\n", "<br/>")


def render_consultation_summary_pdf(encounter: Encounter) -> bytes:
    """Render an authorized A4 ReportLab OPD Consultation Summary PDF."""
    patient = encounter.patient
    hospital_name, hospital_lines = _resolve_hospital_header(patient.hospital)

    watermark_text: str | None = None
    doc_title = "OPD CONSULTATION SUMMARY"
    if encounter.status == EncounterStatus.DRAFT:
        watermark_text = "DRAFT"
        doc_title = "DRAFT OPD CONSULTATION SUMMARY"

    doctor_label = encounter.doctor.display_name if encounter.doctor_id else "Unassigned"
    doc_reg = (
        encounter.doctor.registration_number
        if encounter.doctor_id and encounter.doctor.registration_number
        else "—"
    )
    age_val = patient.age_years_estimate
    if age_val is None and patient.date_of_birth is not None:
        ref_day = (encounter.started_at or encounter.created_at).date()
        dob = patient.date_of_birth
        age_val = ref_day.year - dob.year - (
            (ref_day.month, ref_day.day) < (dob.month, dob.day)
        )
    age_sex = f"{age_val if age_val is not None else '—'} yrs / {patient.sex_at_registration or '—'}"

    metadata_rows: list[tuple[str, str]] = [
        ("Encounter Number", escape(encounter.encounter_number)),
        ("Encounter Status", escape(encounter.status.upper())),
        ("Visit Type", escape(encounter.visit_type)),
        ("Started At (IST)", escape(format_ist_datetime(encounter.started_at))),
        ("Completed At (IST)", escape(format_ist_datetime(encounter.completed_at))),
        ("Department", escape(encounter.department.name)),
        ("Attending Doctor", escape(f"{doctor_label} ({doc_reg})")),
        ("Patient Name", escape(patient.full_name)),
        ("Patient UHID", escape(patient.uhid)),
        ("Age / Sex", escape(age_sex)),
        (
            "Consultation Service",
            escape(
                encounter.consultation_service_name
                or encounter.consultation_service_code
                or encounter.consultation_service_snapshot_status
            ),
        ),
    ]

    summary_rows_raw: list[tuple[str, str]] = [
        ("Chief Complaint", encounter.reason.strip() or "Not recorded")
    ]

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
            vitals_text = (
                f"Temp: {latest_vitals.temperature_c or '—'} °C | "
                f"Pulse: {latest_vitals.pulse_bpm or '—'} bpm | "
                f"RR: {latest_vitals.respiratory_rate or '—'} | "
                f"BP: {bp} | SpO2: {latest_vitals.spo2_percent or '—'}%"
            )
            summary_rows_raw.append(("Nursing Vitals", vitals_text))

    if django_apps.is_installed("apps.emr"):
        PatientAllergy = django_apps.get_model("emr", "PatientAllergy")
        ClinicalDiagnosis = django_apps.get_model("emr", "ClinicalDiagnosis")
        ClinicalNote = django_apps.get_model("emr", "ClinicalNote")

        allergies = list(
            PatientAllergy.objects.filter(patient=patient, status="active").order_by(
                "-created_at"
            )[:10]
        )
        allergy_text = (
            "; ".join(
                f"{a.substance}" + (f" ({a.severity})" if a.severity else "")
                for a in allergies
            )
            if allergies
            else "No active allergies recorded"
        )
        summary_rows_raw.append(("Active Allergies", allergy_text))

        diagnoses = list(
            ClinicalDiagnosis.objects.filter(encounter=encounter, status="active").order_by(
                "-is_primary", "-recorded_at"
            )
        )
        diag_text = (
            "; ".join(
                f"{'[Primary] ' if d.is_primary else ''}{d.diagnosis_text}"
                + (f" [{d.diagnosis_code}]" if d.diagnosis_code else "")
                for d in diagnoses
            )
            if diagnoses
            else "No active diagnosis recorded"
        )
        summary_rows_raw.append(("Diagnoses", diag_text))

        note = (
            ClinicalNote.objects.filter(encounter=encounter)
            .exclude(note_status="superseded")
            .prefetch_related("versions")
            .order_by("-created_at")
            .first()
        )
        if note is not None:
            ver = note.versions.order_by("-version_number").first()
            if ver is not None and isinstance(ver.content, dict):
                parts = [
                    f"{k}: {v}"
                    for k, v in ver.content.items()
                    if isinstance(v, str) and v.strip()
                ]
                if parts:
                    summary_rows_raw.append(
                        (f"Clinical Note (v{ver.version_number})", " | ".join(parts))
                    )

    if django_apps.is_installed("apps.prescriptions"):
        Prescription = django_apps.get_model("prescriptions", "Prescription")
        rx_list = list(
            Prescription.objects.filter(encounter=encounter)
            .exclude(status="cancelled")
            .prefetch_related("items")
            .order_by("created_at")
        )
        if rx_list:
            rx_parts: list[str] = []
            for rx in rx_list:
                meds = ", ".join(
                    f"{it.medicine_name_snapshot} {it.dose} {it.dose_unit} {it.frequency} x {it.duration} {it.duration_unit}"
                    for it in rx.items.all().order_by("line_number")
                )
                rx_parts.append(
                    f"{rx.prescription_number} ({rx.status}): {meds or 'No items'}"
                )
            summary_rows_raw.append(("Prescriptions", "\n".join(rx_parts)))

    if django_apps.is_installed("apps.laboratory"):
        LabOrder = django_apps.get_model("laboratory", "LabOrder")
        lab_orders = list(
            LabOrder.objects.filter(encounter=encounter)
            .exclude(status="cancelled")
            .prefetch_related("items")
            .order_by("ordered_at")
        )
        if lab_orders:
            lab_parts = [
                f"{lo.order_number} ({lo.priority}/{lo.status}): "
                + (
                    ", ".join(it.test_name_snapshot for it in lo.items.all())
                    or "Tests ordered"
                )
                for lo in lab_orders
            ]
            summary_rows_raw.append(("Laboratory Orders", "\n".join(lab_parts)))

    if django_apps.is_installed("apps.radiology"):
        ImagingOrder = django_apps.get_model("radiology", "ImagingOrder")
        rad_orders = list(
            ImagingOrder.objects.filter(encounter=encounter)
            .exclude(status="cancelled")
            .select_related("procedure")
            .order_by("created_at")
        )
        if rad_orders:
            rad_parts = [
                f"{ro.order_number} ({ro.priority}/{ro.status}): {ro.procedure.name}"
                for ro in rad_orders
            ]
            summary_rows_raw.append(("Radiology Orders", "\n".join(rad_parts)))

    referrals = list(
        encounter.referrals.exclude(status="cancelled")
        .select_related("target_department", "target_doctor", "target_doctor__user")
        .order_by("created_at")
    )
    if referrals:
        ref_parts = []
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
            ref_parts.append(
                f"{ref.referral_number} -> {target} [{ref.urgency}/{ref.status}]: {ref.reason}"
            )
        summary_rows_raw.append(("Specialist Referrals", "\n".join(ref_parts)))

    adm_rec = (
        encounter.admission_recommendations.exclude(status="cancelled")
        .select_related("recommended_department")
        .order_by("-created_at")
        .first()
    )
    if adm_rec is not None:
        summary_rows_raw.append(
            (
                "Admission Advice",
                f"{adm_rec.recommendation_number} ({adm_rec.admission_type} / {adm_rec.preferred_ward_type}) "
                f"to {adm_rec.recommended_department.name}: {adm_rec.provisional_diagnosis}",
            )
        )

    try:
        plan = encounter.follow_up_plan
    except Exception:
        plan = None
    if plan is not None and plan.status != "cancelled":
        dept_note = (
            f" ({plan.follow_up_department.name})"
            if plan.follow_up_department_id
            else ""
        )
        fu_text = (
            f"Follow-up on {plan.follow_up_date.isoformat()}{dept_note}: "
            f"{plan.instructions}"
        )
        if plan.warning_signs.strip():
            fu_text = f"{fu_text} | Red flags: {plan.warning_signs.strip()}"
        summary_rows_raw.append(("Follow-Up Plan", fu_text))
    elif encounter.follow_up.strip():
        summary_rows_raw.append(("Follow-Up Advice", encounter.follow_up.strip()))

    table_rows = [[_cell(section), _cell(detail)] for section, detail in summary_rows_raw]

    return build_hospital_pdf_document(
        hospital_name=escape(hospital_name),
        hospital_lines=[escape(line) for line in hospital_lines],
        document_title=doc_title,
        document_number=escape(encounter.encounter_number),
        metadata_rows=metadata_rows,
        table_headers=["Clinical Section", "Consultation Summary"],
        table_rows=table_rows,
        col_widths_mm=[42.0, 136.0],
        summary_rows=[],
        notes=[
            escape(f"Authorized clinician summary for {encounter.encounter_number}. Verify allergies before administering medication.")
        ],
        watermark_text=watermark_text,
    )


def render_medical_certificate_pdf(cert: OpdMedicalCertificate) -> bytes:
    """Render an authorized A4 ReportLab OPD Medical Certificate PDF."""
    patient = cert.patient
    hospital_name, hospital_lines = _resolve_hospital_header(patient.hospital)

    watermark_text = "CANCELLED" if cert.status == CertificateStatus.CANCELLED else None
    type_title_map = {
        "sick_leave": "MEDICAL LEAVE CERTIFICATE",
        "fitness": "MEDICAL FITNESS CERTIFICATE",
        "attendance": "OPD ATTENDANCE CERTIFICATE",
        "medical_unfitness": "MEDICAL REST / UNFITNESS CERTIFICATE",
    }
    doc_title = type_title_map.get(cert.certificate_type, "MEDICAL CERTIFICATE")
    if cert.status == CertificateStatus.CANCELLED:
        doc_title = f"CANCELLED {doc_title}"

    metadata_rows: list[tuple[str, str]] = [
        ("Certificate Number", escape(cert.certificate_number)),
        ("Status", escape(cert.status.upper())),
        ("Issued At (IST)", escape(format_ist_datetime(cert.issued_at))),
        ("Encounter Reference", escape(cert.encounter.encounter_number)),
        ("Patient Name", escape(patient.full_name)),
        ("Patient UHID", escape(patient.uhid)),
        ("Department", escape(cert.department_name_snapshot)),
        ("Certifying Doctor", escape(cert.doctor_name_snapshot)),
        ("Doctor Registration #", escape(cert.doctor_registration_snapshot or "—")),
        ("Valid From", escape(cert.valid_from.isoformat())),
        ("Valid To", escape(cert.valid_to.isoformat() if cert.valid_to else "N/A")),
    ]
    if cert.rest_days is not None:
        metadata_rows.append(("Advised Rest Days", str(cert.rest_days)))
    if cert.status == CertificateStatus.CANCELLED and cert.cancel_reason:
        metadata_rows.append(("Cancellation Reason", escape(cert.cancel_reason)))

    table_rows: list[list[str]] = [
        [_cell("Certificate Category"), _cell(cert.get_certificate_type_display())],
        [_cell("Fitness / Opinion"), _cell(cert.fitness_status.strip() or "As certified below")],
        [_cell("Clinical Remarks"), _cell(cert.clinical_remarks.strip())],
    ]

    return build_hospital_pdf_document(
        hospital_name=escape(hospital_name),
        hospital_lines=[escape(line) for line in hospital_lines],
        document_title=doc_title,
        document_number=escape(cert.certificate_number),
        metadata_rows=metadata_rows,
        table_headers=["Certification Item", "Details"],
        table_rows=table_rows,
        col_widths_mm=[48.0, 130.0],
        summary_rows=[],
        notes=[
            escape(
                f"Issued by {cert.doctor_name_snapshot} ({cert.department_name_snapshot}) for encounter {cert.encounter.encounter_number}."
            )
        ],
        watermark_text=watermark_text,
    )
