from xml.sax.saxutils import escape

from apps.common.pdf import build_hospital_pdf_document, format_ist_datetime


def render_rural_assist_card_pdf(card_data: dict) -> bytes:
    """Render an offline-friendly printable Rural Assisted Care & Referral Card PDF."""
    patient = card_data["patient"]
    hospital = card_data["hospital"]

    hospital_lines = [
        escape(line)
        for line in [
            hospital.address_line or "",
            hospital.district or "",
            hospital.state or "",
            f"PIN: {hospital.pin_code}" if hospital.pin_code else "",
            f"Helpline: {hospital.contact_number}" if hospital.contact_number else "",
        ]
        if line
    ]

    metadata_rows = [
        ("Patient UHID", escape(str(patient.uhid))),
        ("Patient Name", escape(str(card_data["patient_name"]))),
        ("Preferred Language", escape(str(patient.preferred_language).upper())),
        (
            "Assisted Registration",
            "Yes (No Smartphone/Email Required)"
            if patient.is_assisted_registration
            else "No",
        ),
        ("Shared Family Contact", escape(card_data["shared_phone_summary"])),
        (
            "Rural Address",
            escape(card_data["address_summary"] or "Not specified"),
        ),
        ("Generated At", escape(format_ist_datetime(card_data["generated_at"]))),
    ]

    table_rows: list[list[str]] = []
    for camp_reg in card_data.get("camp_registrations", [])[:5]:
        table_rows.append(
            [
                "Health Camp",
                escape(str(camp_reg.camp.camp_code)),
                escape(f"{camp_reg.camp.title_en} ({camp_reg.camp.village_or_locality})"),
            ]
        )
    for ref in card_data.get("referrals", [])[:5]:
        table_rows.append(
            [
                "Hospital Referral",
                escape(str(ref.tracking_number)),
                escape(f"To {ref.target_department.name} [{ref.status}]"),
            ]
        )
    for tag in card_data.get("concession_tags", [])[:5]:
        scheme_label = tag.scheme_info.scheme_code if tag.scheme_info else tag.concession_category
        table_rows.append(
            [
                "Concession / Scheme",
                escape(str(tag.tag_number)),
                escape(f"{scheme_label} ({tag.verification_status})"),
            ]
        )
    for rx in card_data.get("recent_prescriptions", [])[:5]:
        table_rows.append(
            [
                "Printable Rx",
                escape(str(rx["prescription_number"])),
                escape(f"PDF: /api/v1/prescriptions/{rx['id']}/pdf/"),
            ]
        )
    if not table_rows:
        table_rows.append(
            [
                "Assisted Care Card",
                escape(str(patient.uhid)),
                "Bring this UHID card to Reception or Camp desk for assisted follow-up.",
            ]
        )

    summary_rows = [
        ("Active Referrals", str(len(card_data.get("referrals", [])))),
        ("Concession Tags", str(len(card_data.get("concession_tags", [])))),
        ("Scheme Info Desk", "Bring supporting card for Billing/FR-GOV verification"),
    ]
    notes = [
        escape(line)
        for line in card_data.get("instructions_en", [])
        if line
    ]
    notes.append(
        "Clinical record PDF: /api/v1/emr/patients/"
        + str(patient.id)
        + "/clinical-record-pdf/"
    )

    return build_hospital_pdf_document(
        hospital_name=escape(hospital.hospital_name),
        hospital_lines=hospital_lines,
        document_title="Rural Assisted Care & Referral Card",
        document_number=patient.uhid,
        metadata_rows=metadata_rows,
        table_headers=["Category", "Reference #", "Details"],
        table_rows=table_rows,
        col_widths_mm=[38.0, 44.0, 96.0],
        summary_rows=summary_rows,
        notes=notes,
        watermark_text="ASSISTED CARE",
    )
