"""Typed integration contracts for IPD, ICU, Prescriptions (MAR), and HR/Attendance (shifts)."""

import uuid
from decimal import Decimal
from typing import Any

from django.db.models import Sum

from apps.ipd.models import ACTIVE_ADMISSION_STATUSES, Admission

from .models import (
    CareTaskStatus,
    IntakeOutputRecord,
    IoEntryType,
    MarAdministrationStatus,
    MedicationAdministrationRecord,
    NursingAssessment,
    NursingCareTask,
    SeniorApprovalStatus,
    SeniorNursingApproval,
)


def get_admission_nursing_summary(*, admission_id: uuid.UUID) -> dict[str, Any]:
    """Read-only inpatient nursing snapshot consumed by FR-IPD, FR-ICU, and discharge readiness."""
    adm = Admission.objects.filter(id=admission_id).first()
    if adm is None:
        return {}

    latest_vitals = (
        NursingAssessment.objects.filter(admission_id=admission_id)
        .order_by("-recorded_at", "-created_at")
        .first()
    )
    intake_total = (
        IntakeOutputRecord.objects.filter(
            admission_id=admission_id, entry_type=IoEntryType.INTAKE
        ).aggregate(total=Sum("volume_ml"))["total"]
        or Decimal("0.00")
    )
    output_total = (
        IntakeOutputRecord.objects.filter(
            admission_id=admission_id, entry_type=IoEntryType.OUTPUT
        ).aggregate(total=Sum("volume_ml"))["total"]
        or Decimal("0.00")
    )
    pending_tasks = NursingCareTask.objects.filter(
        admission_id=admission_id,
        status__in=[CareTaskStatus.PENDING, CareTaskStatus.IN_PROGRESS],
    ).count()
    pending_mar = MedicationAdministrationRecord.objects.filter(
        admission_id=admission_id,
        administration_status__in=[
            MarAdministrationStatus.SCHEDULED,
            MarAdministrationStatus.EXCEPTION_PENDING,
        ],
    ).count()
    pending_senior_approvals = SeniorNursingApproval.objects.filter(
        admission_id=admission_id,
        status=SeniorApprovalStatus.PENDING,
    ).count()

    return {
        "admission_id": str(admission_id),
        "admission_number": adm.admission_number,
        "admission_active": adm.status in ACTIVE_ADMISSION_STATUSES,
        "latest_assessment_id": str(latest_vitals.id) if latest_vitals else None,
        "latest_assessment_at": (
            latest_vitals.recorded_at.isoformat() if latest_vitals else None
        ),
        "fluid_balance": {
            "total_intake_ml": format(intake_total, ".2f"),
            "total_output_ml": format(output_total, ".2f"),
            "net_balance_ml": format(intake_total - output_total, ".2f"),
        },
        "pending_nursing_tasks": pending_tasks,
        "pending_mar_doses": pending_mar,
        "pending_senior_approvals": pending_senior_approvals,
    }
