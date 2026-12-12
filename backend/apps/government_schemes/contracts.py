"""Typed FR-GOV integration contracts for RUR, PAT, IPD, INS, BIL, PAY, FIN, and MRD."""

from __future__ import annotations

import uuid
from decimal import Decimal

from apps.insurance.contracts import sync_ipd_admission_preauth

FR_GOV_OUTBOX_EVENTS = (
    "gov.authorization.decided.v1",
    "gov.claim.submitted.v1",
    "gov.claim.settled.v1",
    "gov.receivable.recognized.v1",
    "gov.invoice_reconciliation_requested.v1",
)

FR_GOV_REALTIME_CONTRACT = {
    "events": (
        "gov.authorization.updated",
        "gov.claim.updated",
        "gov.settlement.recorded",
    ),
    "zero_phi_enforced": True,
}

FR_GOV_PENDING_DEPENDENCY_GAPS = (
    "External Government Scheme Portal Gateway (PM-JAY / NHA BIS / TMS / State Aarogyasri / EHS): No official agency API credentials or signed portal adapters exist by default; external beneficiary verification and electronic portal submission fail closed with HTTP 424 GOV_EXTERNAL_PORTAL_UNAVAILABLE / FR_GOV_SERVICE_UNAVAILABLE without fabricating scheme eligibility or government package tariffs.",
    "Abhiram FR-FIN (apps.finance): Scheme settlements record durably with outbox contracts (gov.claim.settled.v1, gov.receivable.recognized.v1, gov.invoice_reconciliation_requested.v1) for ledger ingestion; direct automated GL posting fails closed with HTTP 424 FR_FIN_LEDGER_UNAVAILABLE when post_to_finance=true.",
    "Developer A DocumentFile (apps.documents): Claim document metadata and canonical EMR ClinicalNote / MRD index references are supported; external DocumentFile binary attachments fail closed with HTTP 424 DOCUMENT_SERVICE_UNAVAILABLE.",
)


def build_gov_finance_settlement_payload(
    *,
    event_id: uuid.UUID,
    claim,
    settlement,
    correlation_id: uuid.UUID,
    occurred_at_iso: str,
) -> dict:
    """Typed outbox contract published to Abhiram BIL/PAY/FIN ledger consumers."""
    return {
        "event_id": str(event_id),
        "schema_version": 1,
        "source_module": "FR-GOV",
        "settlement_id": str(settlement.id),
        "settlement_number": settlement.settlement_number,
        "claim_id": str(claim.id),
        "claim_number": claim.claim_number,
        "invoice_id": str(claim.invoice_id),
        "patient_id": str(claim.patient_id),
        "scheme_info_id": str(claim.scheme_info_id),
        "scheme_code": claim.scheme_info.scheme_code,
        "currency": "INR",
        "approved_amount": format(Decimal(settlement.approved_amount_snapshot), "f"),
        "settled_amount": format(Decimal(settlement.settled_amount), "f"),
        "tds_or_deduction_amount": format(Decimal(settlement.tds_or_deduction_amount), "f"),
        "disallowed_amount": format(Decimal(settlement.disallowed_amount), "f"),
        "patient_contribution_amount": format(
            Decimal(settlement.patient_contribution_amount), "f"
        ),
        "treasury_payment_reference": settlement.treasury_payment_reference,
        "settlement_date": settlement.settlement_date.isoformat(),
        "occurred_at": occurred_at_iso,
        "correlation_id": str(correlation_id),
    }


__all__ = [
    "FR_GOV_OUTBOX_EVENTS",
    "FR_GOV_REALTIME_CONTRACT",
    "FR_GOV_PENDING_DEPENDENCY_GAPS",
    "build_gov_finance_settlement_payload",
    "sync_ipd_admission_preauth",
]
