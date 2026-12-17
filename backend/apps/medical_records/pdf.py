from apps.common.pdf import build_hospital_pdf_document, format_ist_datetime


def render_mrd_release_export_pdf(export_payload: dict) -> bytes:
    """Render an authorized FR-MRD medical record release export PDF via ReportLab."""
    req_data = export_payload["request"]
    rec_data = export_payload["record"]
    pat_summary = export_payload["patient_summary"]
    clin_summary = export_payload["clinical_summary"]
    hospital = export_payload["hospital"]

    hospital_lines = [
        line
        for line in [
            hospital.address_line or "",
            hospital.district or "",
            hospital.state or "",
            f"PIN: {hospital.pin_code}" if hospital.pin_code else "",
            f"Reg No: {hospital.registration_number}" if hospital.registration_number else "",
        ]
        if line
    ]

    metadata_rows = [
        ("Release Request #", str(req_data.request_number)),
        ("MRD Record #", str(rec_data.record_number)),
        ("Patient UHID", str(pat_summary["uhid"])),
        ("Patient Name", str(pat_summary["full_name"])),
        ("Requested Scope", str(req_data.requested_scope)),
        ("Requester Purpose", str(req_data.requester_type)),
        ("Completeness Status", str(rec_data.completeness_status)),
        ("Discharge Tracking", str(rec_data.discharge_tracking_status)),
        ("Released At", format_ist_datetime(req_data.released_at)),
        ("Released By", str(req_data.released_by.username if req_data.released_by else "—")),
    ]

    table_rows: list[list[str]] = []
    for diag in clin_summary.get("diagnoses", [])[:15]:
        table_rows.append(
            [
                "Diagnosis",
                str(diag.get("diagnosis_type") or "—"),
                str(diag.get("diagnosis_text") or "—"),
            ]
        )
    for note in clin_summary.get("notes", [])[:15]:
        table_rows.append(
            [
                "EMR Note",
                f"{note.get('note_type', '—')} ({note.get('note_status', '—')})",
                f"Version {note.get('current_version', 1)}",
            ]
        )
    for doc in export_payload.get("documents", [])[:15]:
        table_rows.append(
            [
                "Classified Doc",
                str(doc.document_category),
                f"{doc.document_number}: {doc.title}",
            ]
        )
    if not table_rows:
        table_rows.append(["Index Entry", str(rec_data.record_source_type), "No clinical items linked"])

    summary_rows = [
        ("Exported At", format_ist_datetime(export_payload["exported_at"])),
        ("Export Count", str(req_data.export_count)),
        ("Legal Hold", "Yes" if rec_data.is_legal_hold else "No"),
        ("Record Version", str(rec_data.version)),
    ]

    notes = [
        f"Release Notes: {req_data.release_notes or 'Authorized MRD controlled copy release.'}",
        "Strictly confidential medical record export (POL-11 / FR-MRD).",
    ]
    if clin_summary.get("discharge_summary"):
        ds = clin_summary["discharge_summary"]
        notes.insert(
            0,
            f"Discharge Summary {ds.get('summary_number', '')}: {ds.get('final_diagnosis', '')}",
        )

    return build_hospital_pdf_document(
        hospital_name=hospital.hospital_name,
        hospital_lines=hospital_lines,
        document_title="Medical Record Release Export",
        document_number=req_data.request_number,
        metadata_rows=metadata_rows,
        table_headers=["Section", "Classification / Status", "Summary"],
        table_rows=table_rows,
        col_widths_mm=[38.0, 52.0, 88.0],
        summary_rows=summary_rows,
        notes=notes,
        watermark_text="RELEASED COPY",
    )
