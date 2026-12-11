"""Typed cross-module FR-MAT contracts and fail-closed Blood Bank (FR-BBK) fulfillment guard."""

import uuid
from typing import Any

from django.apps import apps as django_apps

from apps.common.exceptions import NextCareApiError

from .models import (
    ACTIVE_MATERNITY_EPISODE_STATUSES,
    MaternityEpisode,
    NewbornRecord,
)


def get_maternity_summary_for_admission(*, admission_id: uuid.UUID) -> dict[str, Any]:
    """Read-only maternal & newborn delivery summary anchored to IPD Admission."""
    ep = (
        MaternityEpisode.objects.select_related("department", "current_bed", "labour_record")
        .prefetch_related("newborns", "postnatal_checks")
        .filter(admission_id=admission_id)
        .first()
    )
    if ep is None:
        return {}
    newborns = list(ep.newborns.select_related("newborn_patient").order_by("birth_order"))
    return {
        "episode_id": str(ep.id),
        "episode_number": ep.episode_number,
        "status": ep.status,
        "risk_category": ep.risk_category,
        "gravida": ep.gravida,
        "para": ep.para,
        "fetus_count_expected": ep.fetus_count_expected,
        "has_labour_record": hasattr(ep, "labour_record"),
        "newborn_count": len(newborns),
        "newborns": [
            {
                "newborn_record_id": str(nb.id),
                "newborn_record_number": nb.newborn_record_number,
                "newborn_patient_id": str(nb.newborn_patient_id),
                "newborn_uhid": nb.newborn_patient.uhid,
                "birth_order": nb.birth_order,
                "delivery_outcome": nb.delivery_outcome,
                "care_status": nb.care_status,
            }
            for nb in newborns
        ],
    }


def get_newborn_lineage_for_patient(*, patient_id: uuid.UUID) -> dict[str, Any]:
    """Return canonical newborn <-> mother linkage for PAT/EMR/POR traceability."""
    nb = (
        NewbornRecord.objects.select_related(
            "mother_patient", "newborn_patient", "episode", "mother_guardian_record"
        )
        .filter(newborn_patient_id=patient_id)
        .first()
    )
    if nb is None:
        return {}
    return {
        "newborn_record_id": str(nb.id),
        "newborn_record_number": nb.newborn_record_number,
        "episode_id": str(nb.episode_id),
        "episode_number": nb.episode.episode_number,
        "mother_patient_id": str(nb.mother_patient_id),
        "mother_uhid": nb.mother_patient.uhid,
        "newborn_patient_id": str(nb.newborn_patient_id),
        "newborn_uhid": nb.newborn_patient.uhid,
        "birth_order": nb.birth_order,
        "plurality_total": nb.plurality_total,
        "delivered_at": nb.delivered_at.isoformat(),
        "guardian_record_id": str(nb.mother_guardian_record_id) if nb.mother_guardian_record_id else None,
    }


def has_active_maternity_episode_for_mother(
    *, hospital_id: uuid.UUID, mother_patient_id: uuid.UUID
) -> bool:
    return MaternityEpisode.objects.filter(
        hospital_id=hospital_id,
        mother_patient_id=mother_patient_id,
        status__in=list(ACTIVE_MATERNITY_EPISODE_STATUSES),
    ).exists()


def validate_bbk_fulfillment_contract_available() -> Any:
    """Fail closed unless FR-BBK provides an approved blood-unit compatibility & issue contract."""
    if not django_apps.is_installed("apps.blood_bank"):
        raise NextCareApiError(
            code="BBK_FULFILLMENT_UNAVAILABLE",
            message="Blood Bank module is not installed; blood unit cross-match/issue fails closed.",
            status_code=424,
        )
    from apps import blood_bank as bbk_pkg

    contracts_mod = getattr(bbk_pkg, "contracts", None)
    issue_fn = (
        getattr(contracts_mod, "issue_compatible_blood_unit_contract", None)
        if contracts_mod is not None
        else None
    )
    if not callable(issue_fn):
        raise NextCareApiError(
            code="BBK_FULFILLMENT_UNAVAILABLE",
            message=(
                "FR-BBK currently implements clinician BloodRequest intake only; blood-group inventory, "
                "cross-match compatibility, and unit issue contracts are unavailable and fail closed."
            ),
            status_code=424,
        )
    return issue_fn


FR_MAT_REALTIME_CONTRACT = {
    "events": (
        "maternity.episode.updated",
        "maternity.labour.updated",
        "maternity.newborn.updated",
        "maternity.postnatal.updated",
    ),
    "zero_phi_enforced": True,
}

FR_MAT_PENDING_DEPENDENCY_GAPS = (
    "FR-BBK Fulfillment (blood group inventory, donor screening, cross-match compatibility & unit issue): apps.blood_bank provides intake BloodRequest only; blood compatibility/issue endpoints fail closed with 424 BBK_FULFILLMENT_UNAVAILABLE.",
    "FR-HR / FR-ATT (Labour-ward obstetrician/midwife shift roster): owned by Developer D, not yet integrated.",
)
