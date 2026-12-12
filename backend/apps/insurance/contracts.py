"""Typed FR-INS integration contracts for IPD, BIL, PAY, FIN, GOV, EMR, and MRD."""

from __future__ import annotations

import uuid
from decimal import Decimal

from apps.ipd.models import Admission, InsurancePreauthStatus

FR_INS_OUTBOX_EVENTS = (
    "ins.preauth.decided.v1",
    "ins.claim.submitted.v1",
    "ins.claim.settled.v1",
    "ins.receivable.recognized.v1",
    "ins.invoice_reconciliation_requested.v1",
)

FR_INS_REALTIME_CONTRACT = {
    "events": (
        "ins.preauth.updated",
        "ins.claim.updated",
        "ins.settlement.recorded",
    ),
    "zero_phi_enforced": True,
}

FR_INS_PENDING_DEPENDENCY_GAPS = (
    "External Payer / TPA Gateway Adapter: No live third-party TPA/insurer portal credentials or API SDKs exist by default; external eligibility verification and electronic payer submission fail closed with HTTP 424 INSURANCE_PAYER_ADAPTER_UNAVAILABLE without fabricating insurer approvals.",
    "Abhiram FR-FIN (apps.finance): Insurance settlements persist durably with outbox events (ins.claim.settled.v1, ins.receivable.recognized.v1, ins.invoice_reconciliation_requested.v1) for ledger consumer ingestion; direct GL journal posting fails closed with HTTP 424 FR_FIN_LEDGER_UNAVAILABLE when post_to_finance=true.",
    "Developer A DocumentFile (apps.documents): Claim document metadata and canonical EMR ClinicalNote / MRD index references are supported; external DocumentFile binary attachments fail closed with HTTP 424 DOCUMENT_SERVICE_UNAVAILABLE.",
    "Upcoming FR-GOV (apps.government_schemes): Hospital/TPA masters include GOVT_SCHEME_PARTNER categorization and typed pre-auth/claim integration points without inventing unapproved scheme tariff or entitlement rules.",
)


def build_finance_receivable_event_payload(
    *,
    event_id: uuid.UUID,
    claim,
    settlement,
    correlation_id: uuid.UUID,
    occurred_at_iso: str,
) -> dict:
    """Typed outbox schema published to Abhiram's BIL/PAY/FIN ledger consumers."""
    return {
        "event_id": str(event_id),
        "schema_version": 1,
        "source_module": "FR-INS",
        "settlement_id": str(settlement.id),
        "settlement_number": settlement.settlement_number,
        "claim_id": str(claim.id),
        "claim_number": claim.claim_number,
        "invoice_id": str(claim.invoice_id),
        "patient_id": str(claim.patient_id),
        "insurer_id": str(claim.insurer_id),
        "insurer_code": claim.insurer.insurer_code,
        "currency": "INR",
        "approved_amount": format(Decimal(settlement.approved_amount_snapshot), "f"),
        "settled_amount": format(Decimal(settlement.settled_amount), "f"),
        "tds_deducted_amount": format(Decimal(settlement.tds_deducted_amount), "f"),
        "disallowed_amount": format(Decimal(settlement.disallowed_amount), "f"),
        "patient_copay_amount": format(Decimal(settlement.patient_copay_amount), "f"),
        "payment_reference": settlement.payment_reference,
        "settlement_date": settlement.settlement_date.isoformat(),
        "occurred_at": occurred_at_iso,
        "correlation_id": str(correlation_id),
    }


def sync_ipd_admission_preauth(
    *,
    admission_id: uuid.UUID | None,
    payer_category: str,
    preauth_reference: str,
    preauth_status: str,
) -> None:
    """Synchronize canonical IPD Admission pre-auth tracking fields inside caller transaction."""
    if admission_id is None:
        return
    adm = Admission.objects.select_for_update().filter(id=admission_id).first()
    if adm is None:
        return
    if preauth_status in InsurancePreauthStatus.values:
        adm.insurance_preauth_status = preauth_status
    if payer_category:
        adm.insurance_payer_category = payer_category[:40]
    if preauth_reference:
        adm.insurance_preauth_reference = preauth_reference[:80]
    adm.save(
        update_fields=[
            "insurance_payer_category",
            "insurance_preauth_reference",
            "insurance_preauth_status",
            "updated_at",
        ]
    )
