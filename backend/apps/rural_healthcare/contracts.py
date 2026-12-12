"""Typed FR-RUR contracts for FR-PAT, FR-OPD, FR-BIL, FR-GOV, FR-TEL, and FR-COM."""

FR_RUR_OUTBOX_EVENTS = (
    "rur.patient.assisted_registered.v1",
    "rur.camp.enrolled.v1",
    "rur.referral.tracked.v1",
    "rur.concession.tagged.v1",
    "rur.telemedicine.assist_requested.v1",
    "rur.downtime_batch.reconciled.v1",
)

FR_RUR_REALTIME_CONTRACT = {
    "events": (
        "rur.camp.updated",
        "rur.referral.updated",
        "rur.sync_batch.updated",
    ),
    "zero_phi_enforced": True,
}

FR_RUR_PENDING_DEPENDENCY_GAPS = (
    "FR-GOV (Government Healthcare Schemes): apps.government_schemes is owned by Developer A and not yet installed; FR-RUR stores hospital-configured scheme info and pending beneficiary tags, failing closed with HTTP 424 FR_GOV_SERVICE_UNAVAILABLE on external eligibility verification or claim settlement.",
    "FR-TEL (Telemedicine): apps.telemedicine is not yet implemented; FR-RUR supports consented assisted telemedicine facilitation requests and fails closed with HTTP 424 FR_TEL_SERVICE_UNAVAILABLE when attempting live session dispatch.",
    "FR-COM (External SMS/WhatsApp/IVR Communication Gateways): apps.communications is owned by Developer A and not yet installed; FR-RUR provides bilingual EN/TE printable cards, regional instructions, and token announcement text locally while external SMS/WhatsApp dispatch fails closed with HTTP 424 FR_COM_SERVICE_UNAVAILABLE.",
    "FR-RUR Outbox Consumers: rur.* integration events persist durably in IntegrationOutbox; downstream external consumers remain deferred and schedule_outbox_dispatch logs a non-fatal warning.",
)
