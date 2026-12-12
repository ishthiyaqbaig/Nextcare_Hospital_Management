"""Typed FR-QLT integration contracts, baseline policy templates & pending dependency gaps."""

from __future__ import annotations

FR_QLT_OUTBOX_EVENTS = (
    "qlt.grievance.created.v1",
    "qlt.grievance.assigned.v1",
    "qlt.grievance.closed.v1",
    "qlt.incident.reported.v1",
    "qlt.incident.investigated.v1",
    "qlt.incident.closed.v1",
    "qlt.infection.recorded.v1",
    "qlt.capa.updated.v1",
    "qlt.audit_run.completed.v1",
)

FR_QLT_PENDING_MODULE_CONTRACTS = (
    "FR-PHM",
    "FR-CSSD",
    "FR-HSK",
    "FR-AST",
)

FR_QLT_PENDING_DEPENDENCY_GAPS = (
    "FR-PHM (Pharmacy Dispense & Batch Returns): apps.pharmacy dispense-batch sub-ledger is deferred; FR-QLT links medication-safety incidents to canonical Prescription & Nursing MAR records and stores typed pending_external_module='FR-PHM' references without duplicating pharmacy inventory.",
    "FR-CSSD (Sterile Supply), FR-HSK (Housekeeping) & FR-AST (Biomedical/Asset Maintenance): Developer D modules are not yet installed; FR-QLT captures sterile-breach, sanitation/infection, and equipment-safety incidents and CAPA references cleanly using typed external reference contracts pending live module FK/outbox consumers.",
    "FR-ADM DocumentFile Binary Attachment Storage: Malware-scanned attachment uploads remain blocked until Developer A's centralized DocumentFile quarantine service is available.",
)

BASELINE_QUALITY_CATEGORY_TEMPLATES: tuple[dict[str, object], ...] = (
    # Grievances / Complaints
    {
        "domain_type": "complaint",
        "category_code": "WAIT_TIME_DELAY",
        "name": "OPD / Service Wait Time Delay",
        "default_severity": "minor",
        "requires_director_closure": False,
        "sla_target_hours": 48,
    },
    {
        "domain_type": "complaint",
        "category_code": "STAFF_COMMUNICATION",
        "name": "Staff Conduct or Communication Concern",
        "default_severity": "moderate",
        "requires_director_closure": False,
        "sla_target_hours": 72,
    },
    {
        "domain_type": "complaint",
        "category_code": "BILLING_DISPUTE",
        "name": "Billing / Estimate Transparency Complaint",
        "default_severity": "moderate",
        "requires_director_closure": False,
        "sla_target_hours": 48,
    },
    {
        "domain_type": "complaint",
        "category_code": "CLINICAL_CARE_CONCERN",
        "name": "Clinical Care & Safety Grievance",
        "default_severity": "major",
        "requires_director_closure": True,
        "sla_target_hours": 24,
    },
    # Clinical / Patient-Safety Incidents
    {
        "domain_type": "incident",
        "category_code": "PATIENT_FALL",
        "name": "Inpatient / Outpatient Fall",
        "default_severity": "moderate",
        "requires_director_closure": False,
        "sla_target_hours": 24,
    },
    {
        "domain_type": "incident",
        "category_code": "NEAR_MISS_EVENT",
        "name": "Prevented Near-Miss Safety Event",
        "default_severity": "near_miss",
        "requires_director_closure": False,
        "sla_target_hours": 72,
    },
    {
        "domain_type": "incident",
        "category_code": "SURGICAL_SAFETY_VARIANCE",
        "name": "Perioperative / Surgical Safety Variance",
        "default_severity": "critical_sentinel",
        "requires_director_closure": True,
        "sla_target_hours": 12,
    },
    {
        "domain_type": "incident",
        "category_code": "MATERNAL_NEONATAL_SAFETY",
        "name": "Maternal / Neonatal Safety Incident",
        "default_severity": "critical_sentinel",
        "requires_director_closure": True,
        "sla_target_hours": 12,
    },
    # Medication Safety Incidents
    {
        "domain_type": "medication_safety",
        "category_code": "HIGH_ALERT_MED_ERROR",
        "name": "High-Alert Medication Prescribing / MAR Variance",
        "default_severity": "major",
        "requires_director_closure": True,
        "sla_target_hours": 12,
    },
    {
        "domain_type": "medication_safety",
        "category_code": "ADVERSE_DRUG_REACTION",
        "name": "Suspected Adverse Drug Reaction (ADR)",
        "default_severity": "moderate",
        "requires_director_closure": False,
        "sla_target_hours": 24,
    },
    # Infection Control
    {
        "domain_type": "infection_control",
        "category_code": "SSI_SURGICAL",
        "name": "Surgical Site Infection (SSI)",
        "default_severity": "major",
        "requires_director_closure": True,
        "sla_target_hours": 24,
    },
    {
        "domain_type": "infection_control",
        "category_code": "CLABSI_LINE",
        "name": "Central Line-Associated Bloodstream Infection",
        "default_severity": "critical_sentinel",
        "requires_director_closure": True,
        "sla_target_hours": 12,
    },
    {
        "domain_type": "infection_control",
        "category_code": "NEEDLE_STICK_SHARPS",
        "name": "Staff Needle-Stick / Sharps Exposure",
        "default_severity": "moderate",
        "requires_director_closure": False,
        "sla_target_hours": 12,
    },
)

BASELINE_QUALITY_AUDIT_CHECKLIST_TEMPLATES: tuple[dict[str, object], ...] = (
    {
        "checklist_code": "QLT_WHO_OT_SAFETY",
        "title": "Perioperative Surgical Safety Quality Audit",
        "audit_domain": "ot_safety",
        "items": [
            {"item_code": "OT-01", "question": "Sign-in patient identity & site marking documented", "weight": 25, "is_critical": True},
            {"item_code": "OT-02", "question": "Sterile instrument batch verification recorded", "weight": 25, "is_critical": True},
            {"item_code": "OT-03", "question": "Time-out antibiotic prophylaxis confirmed", "weight": 25, "is_critical": False},
            {"item_code": "OT-04", "question": "Sign-out sponge/instrument count complete", "weight": 25, "is_critical": True},
        ],
    },
    {
        "checklist_code": "QLT_ICU_IPC_BUNDLE",
        "title": "ICU Infection Control & Hand Hygiene Audit",
        "audit_domain": "infection_control",
        "items": [
            {"item_code": "IPC-01", "question": "Hand hygiene compliance verified at bedside", "weight": 30, "is_critical": True},
            {"item_code": "IPC-02", "question": "Isolation signage & PPE availability verified", "weight": 30, "is_critical": True},
            {"item_code": "IPC-03", "question": "High-touch surface & housekeeping log complete", "weight": 20, "is_critical": False},
            {"item_code": "IPC-04", "question": "Biomedical waste segregation compliant", "weight": 20, "is_critical": False},
        ],
    },
    {
        "checklist_code": "QLT_MED_HIGH_ALERT",
        "title": "High-Alert Medication & MAR Double-Check Audit",
        "audit_domain": "medication_safety",
        "items": [
            {"item_code": "MED-01", "question": "Patient allergy screening documented before order", "weight": 35, "is_critical": True},
            {"item_code": "MED-02", "question": "Two-nurse verification recorded on MAR high-alert dose", "weight": 35, "is_critical": True},
            {"item_code": "MED-03", "question": "LASA storage separation verified in ward stock", "weight": 30, "is_critical": False},
        ],
    },
)
