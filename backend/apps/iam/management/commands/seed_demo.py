import os
import secrets
from datetime import date, time
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.administration.models import (
    Department,
    DocumentNumberSequence,
    HospitalProfile,
    ServiceCatalog,
    Specialization,
    SystemConfiguration,
    Tariff,
)
from apps.appointments.models import DoctorProfile, DoctorSchedule
from apps.iam.constants import BASELINE_ROLES, V4_PORTALS
from apps.iam.models import (
    AccountState,
    IdentityType,
    Permission,
    PermissionAction,
    Role,
    RolePermission,
    ScopeType,
    User,
    UserRole,
    Workspace,
    WorkspaceGrant,
)


def _resolve_dev_password(repo_root: Path) -> str:
    """Resolve local-only demo password without hardcoding or printing to stdout."""
    env_pw = os.environ.get("NEXTCARE_DEMO_USER_PASSWORD", "").strip()
    if env_pw:
        return env_pw

    secrets_dir = repo_root / "secrets"
    secrets_dir.mkdir(parents=True, exist_ok=True)
    pw_file = secrets_dir / "demo_seed_password.txt"
    if pw_file.exists():
        stored = pw_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    generated = secrets.token_urlsafe(18)
    pw_file.write_text(generated + "\n", encoding="utf-8")
    return generated


class Command(BaseCommand):
    help = "Idempotently seed synthetic NextCare baseline data for local development only."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_demo is restricted to local development (DEBUG=True) and cannot run in production."
            )

        now = timezone.now()
        dev_password = _resolve_dev_password(settings.REPO_ROOT)

        # 1. Synthetic Hospital Profile
        hospital, _ = HospitalProfile.objects.get_or_create(
            hospital_code="LKSH",
            defaults={
                "hospital_name": "Lakshmi Kishore Super Speciality Hospital (Synthetic Demo)",
                "registration_number": "DEMO-REG-001",
                "district": "Demo District",
                "state": "Andhra Pradesh",
                "currency_code": "INR",
                "timezone_name": "Asia/Kolkata",
                "is_active": True,
            },
        )

        # 2. Document Number Sequences
        for doc_type, prefix in [
            ("UHID", "NC"),
            ("APPOINTMENT", "APT"),
            ("QUEUE_TOKEN", "Q"),
            ("ENCOUNTER", "ENC"),
            ("OPD_REFERRAL", "REF"),
            ("OPD_ADMISSION_REC", "ADMREC"),
            ("OPD_CERTIFICATE", "CERT"),
            ("BED_ALLOCATION", "BED"),
            ("BED_TRANSFER", "TRF"),
            ("IPD_ADMISSION", "IPD"),
            ("IPD_PROGRESS_NOTE", "IPDN"),
            ("IPD_ORDER", "IPDO"),
            ("IPD_DISCHARGE_SUMMARY", "DSUM"),
            ("LAB_ORDER", "LAB"),
            ("RAD_ORDER", "RAD"),
            ("RAD_REPORT", "RADR"),
            ("PRESCRIPTION", "RX"),
            ("INVOICE", "INV"),
            ("PAYMENT", "PAY"),
            ("RECEIPT", "RCP"),
            ("NURSING_ASSESSMENT", "NUR"),
            ("NURSING_CARE_PLAN", "NURCP"),
            ("NURSING_MAR", "MAR"),
            ("NURSING_IO", "NURIO"),
            ("NURSING_SHIFT_HANDOVER", "NURSH"),
            ("NURSING_SENIOR_APPROVAL", "NURSA"),
            ("ER_VISIT", "ER"),
            ("ER_TEMP_PATIENT", "TMP"),
            ("ER_TRIAGE", "ERT"),
            ("ER_STAT_ORDER", "ERST"),
            ("ER_BILLING_EXCEPTION", "ERBX"),
            ("ER_RECONCILIATION", "ERREC"),
            ("OT_SURGERY", "OT"),
            ("OT_PREOP", "OTPRE"),
            ("OT_STERILE_CHECK", "OTCSS"),
            ("OT_ANAESTHESIA", "OTAN"),
            ("OT_OPERATIVE_NOTE", "OTOP"),
            ("OT_CONSUMABLE", "OTCON"),
            ("OT_RECOVERY", "OTREC"),
            ("ICU_STAY", "ICU"),
            ("ICU_FLOWSHEET", "ICUF"),
            ("ICU_DEVICE_READING", "ICUD"),
            ("ICU_NOTE", "ICUN"),
            ("ICU_ESCALATION", "ICUE"),
            ("REFUND", "RFD"),
            ("RESCHEDULE_REQUEST", "RREQ"),
            ("PORTAL_FEEDBACK", "PFBK"),
        ]:
            DocumentNumberSequence.objects.get_or_create(
                document_type=doc_type,
                financial_year="2026-27",
                defaults={"prefix": prefix, "current_value": 1000, "padding_length": 6},
            )

        # 3. Baseline Departments & Specializations
        dept_specs = [
            ("ADM", "Hospital Administration", False, False),
            ("REC", "Reception & Front Office", False, False),
            ("OPD-GEN", "General Medicine", True, True),
            ("EMER", "Emergency & Casualty", True, False),
            ("OT", "Operation Theatre & Anaesthesia", True, False),
            ("ICU", "Intensive Care Unit", True, False),
            ("LAB", "Central Laboratory", True, False),
            ("RAD", "Radiology", True, False),
            ("PHM", "Hospital Pharmacy", False, False),
            ("BIL", "Billing & Cash Counter", False, False),
        ]
        departments: dict[str, Department] = {}
        for code, name, is_clinical, allows_appts in dept_specs:
            dept, _ = Department.objects.get_or_create(
                code=code,
                defaults={
                    "hospital": hospital,
                    "name": name,
                    "is_clinical": is_clinical,
                    "allows_appointments": allows_appts,
                    "is_active": True,
                },
            )
            departments[code] = dept

        gen_med_spec, _ = Specialization.objects.get_or_create(
            code="GEN-MED", defaults={"name": "General Medicine", "is_active": True}
        )

        # 4. All 16 Baseline Roles (exact source IDs and names)
        roles: dict[str, Role] = {}
        for code, name, desc in BASELINE_ROLES:
            role, _ = Role.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "description": desc,
                    "is_system_role": True,
                    "is_active": True,
                },
            )
            roles[code] = role

        # 5. All 24 V4 Portal Experiences
        workspaces: dict[str, Workspace] = {}
        for portal in V4_PORTALS:
            ws, _ = Workspace.objects.get_or_create(
                slug=portal["slug"],
                defaults={
                    "portal_index": portal["index"],
                    "name": portal["name"],
                    "audience": portal["audience"],
                    "accent_hex": portal["accent"],
                    "requires_grant": portal["requires_grant"],
                    "is_enabled": True,
                },
            )
            workspaces[portal["slug"]] = ws

        # 6. Explicit Permissions & RolePermission Bindings
        perm_defs = [
            ("FR-ADM", "master_data", PermissionAction.VIEW),
            ("FR-ADM", "master_data", PermissionAction.CONFIGURE),
            ("FR-ADM", "departments", PermissionAction.VIEW),
            ("FR-ADM", "specializations", PermissionAction.VIEW),
            ("FR-ADM", "service_catalog", PermissionAction.VIEW),
            ("FR-ADM", "tariff", PermissionAction.VIEW),
            ("FR-ADM", "tariff_resolve", PermissionAction.VIEW),
            ("FR-ADM", "tariff", PermissionAction.CONFIGURE),
            ("FR-ADM", "document_sequences", PermissionAction.VIEW),
            ("FR-ADM", "document_sequences", PermissionAction.CONFIGURE),
            ("FR-IAM", "roles", PermissionAction.VIEW),
            ("FR-IAM", "permissions", PermissionAction.VIEW),
            ("FR-IAM", "users", PermissionAction.ADMINISTER_ACCESS),
            ("FR-PAT", "patient", PermissionAction.CREATE),
            ("FR-PAT", "patient", PermissionAction.VIEW),
            ("FR-PAT", "patient", PermissionAction.UPDATE),
            ("FR-APT", "appointment", PermissionAction.VIEW),
            ("FR-APT", "appointment", PermissionAction.CREATE),
            ("FR-APT", "appointment", PermissionAction.UPDATE),
            ("FR-APT", "appointment", PermissionAction.CANCEL),
            ("FR-QUE", "queue_token", PermissionAction.VIEW),
            ("FR-QUE", "queue_token", PermissionAction.CREATE),
            ("FR-QUE", "queue_token", PermissionAction.UPDATE),
            ("FR-QUE", "queue_token", PermissionAction.CANCEL),
            ("FR-OPD", "encounter", PermissionAction.VIEW),
            ("FR-OPD", "encounter", PermissionAction.CREATE),
            ("FR-OPD", "encounter", PermissionAction.UPDATE),
            ("FR-EMR", "patient_timeline", PermissionAction.VIEW),
            ("FR-EMR", "allergy", PermissionAction.VIEW),
            ("FR-EMR", "allergy", PermissionAction.CREATE),
            ("FR-EMR", "diagnosis", PermissionAction.VIEW),
            ("FR-EMR", "diagnosis", PermissionAction.CREATE),
            ("FR-EMR", "clinical_note", PermissionAction.VIEW),
            ("FR-EMR", "clinical_note", PermissionAction.CREATE),
            ("FR-EMR", "clinical_note", PermissionAction.UPDATE),
            ("FR-NUR", "worklist", PermissionAction.VIEW),
            ("FR-NUR", "assessment", PermissionAction.VIEW),
            ("FR-NUR", "assessment", PermissionAction.CREATE),
            ("FR-NUR", "assessment", PermissionAction.UPDATE),
            ("FR-NUR", "care_plan", PermissionAction.VIEW),
            ("FR-NUR", "care_plan", PermissionAction.CREATE),
            ("FR-NUR", "care_plan", PermissionAction.UPDATE),
            ("FR-NUR", "mar", PermissionAction.VIEW),
            ("FR-NUR", "mar", PermissionAction.CREATE),
            ("FR-NUR", "mar", PermissionAction.ADMINISTER),
            ("FR-NUR", "intake_output", PermissionAction.VIEW),
            ("FR-NUR", "intake_output", PermissionAction.CREATE),
            ("FR-NUR", "handover", PermissionAction.VIEW),
            ("FR-NUR", "handover", PermissionAction.CREATE),
            ("FR-NUR", "handover", PermissionAction.UPDATE),
            ("FR-NUR", "senior_approval", PermissionAction.APPROVE),
            ("FR-NUR", "senior_approval", PermissionAction.REJECT),
            ("FR-RX", "medicine", PermissionAction.VIEW),
            ("FR-RX", "medicine", PermissionAction.CONFIGURE),
            ("FR-RX", "prescription", PermissionAction.VIEW),
            ("FR-RX", "prescription", PermissionAction.CREATE),
            ("FR-RX", "prescription", PermissionAction.UPDATE),
            ("FR-RX", "prescription", PermissionAction.APPROVE),
            ("FR-RX", "prescription", PermissionAction.CANCEL),
            ("FR-LAB", "lab_test", PermissionAction.VIEW),
            ("FR-LAB", "lab_order", PermissionAction.VIEW),
            ("FR-LAB", "lab_order", PermissionAction.CREATE),
            ("FR-LAB", "lab_order", PermissionAction.CANCEL),
            ("FR-LAB", "lab_report", PermissionAction.VIEW),
            ("FR-LAB", "lab_critical", PermissionAction.VIEW),
            ("FR-LAB", "lab_critical", PermissionAction.UPDATE),
            ("FR-LAB", "lab_result", PermissionAction.CREATE),
            ("FR-LAB", "lab_result", PermissionAction.RELEASE),
            ("FR-RAD", "procedure", PermissionAction.VIEW),
            ("FR-RAD", "procedure", PermissionAction.CONFIGURE),
            ("FR-RAD", "order", PermissionAction.VIEW),
            ("FR-RAD", "order", PermissionAction.CREATE),
            ("FR-RAD", "order", PermissionAction.UPDATE),
            ("FR-RAD", "order", PermissionAction.CANCEL),
            ("FR-RAD", "report", PermissionAction.VIEW),
            ("FR-RAD", "report", PermissionAction.CREATE),
            ("FR-RAD", "report", PermissionAction.UPDATE),
            ("FR-RAD", "report", PermissionAction.APPROVE),
            ("FR-RAD", "report", PermissionAction.RELEASE),
            ("FR-PHM", "dispensation", PermissionAction.DISPENSE),
            ("FR-BBK", "blood_request", PermissionAction.VIEW),
            ("FR-BIL", "charge", PermissionAction.VIEW),
            ("FR-BIL", "charge", PermissionAction.CREATE),
            ("FR-BIL", "reconciliation", PermissionAction.VIEW),
            ("FR-BIL", "reconciliation", PermissionAction.UPDATE),
            ("FR-BIL", "invoice", PermissionAction.VIEW),
            ("FR-BIL", "invoice", PermissionAction.CREATE),
            ("FR-BIL", "invoice", PermissionAction.UPDATE),
            ("FR-PAY", "payment", PermissionAction.VIEW),
            ("FR-PAY", "payment", PermissionAction.CREATE),
            ("FR-PAY", "refund", PermissionAction.VIEW),
            ("FR-PAY", "refund", PermissionAction.CREATE),
            ("FR-PAY", "refund", PermissionAction.UPDATE),
            ("FR-PAY", "refund", PermissionAction.APPROVE),
            ("FR-PAY", "refund", PermissionAction.REJECT),
            ("FR-BED", "ward", PermissionAction.VIEW),
            ("FR-BED", "ward", PermissionAction.CONFIGURE),
            ("FR-BED", "bed", PermissionAction.VIEW),
            ("FR-BED", "bed", PermissionAction.CONFIGURE),
            ("FR-BED", "bed", PermissionAction.ALLOCATE),
            ("FR-BED", "bed", PermissionAction.TRANSFER),
            ("FR-BED", "bed", PermissionAction.RELEASE),
            ("FR-BED", "bed", PermissionAction.UPDATE),
            ("FR-IPD", "admission", PermissionAction.VIEW),
            ("FR-IPD", "admission", PermissionAction.CREATE),
            ("FR-IPD", "admission", PermissionAction.UPDATE),
            ("FR-IPD", "admission", PermissionAction.TRANSFER),
            ("FR-IPD", "admission", PermissionAction.RELEASE),
            ("FR-IPD", "progress_note", PermissionAction.CREATE),
            ("FR-IPD", "order", PermissionAction.CREATE),
            ("FR-IPD", "order", PermissionAction.UPDATE),
            ("FR-IPD", "charge", PermissionAction.CREATE),
            ("FR-ER", "visit", PermissionAction.VIEW),
            ("FR-ER", "visit", PermissionAction.CREATE),
            ("FR-ER", "visit", PermissionAction.UPDATE),
            ("FR-ER", "triage", PermissionAction.VIEW),
            ("FR-ER", "triage", PermissionAction.CREATE),
            ("FR-ER", "assessment", PermissionAction.VIEW),
            ("FR-ER", "assessment", PermissionAction.CREATE),
            ("FR-ER", "stat_order", PermissionAction.VIEW),
            ("FR-ER", "stat_order", PermissionAction.CREATE),
            ("FR-ER", "stat_order", PermissionAction.UPDATE),
            ("FR-ER", "billing_exception", PermissionAction.VIEW),
            ("FR-ER", "billing_exception", PermissionAction.CREATE),
            ("FR-ER", "billing_exception", PermissionAction.APPROVE),
            ("FR-ER", "reconciliation", PermissionAction.VIEW),
            ("FR-ER", "reconciliation", PermissionAction.CREATE),
            ("FR-ER", "reconciliation", PermissionAction.APPROVE),
            ("FR-ER", "disposition", PermissionAction.CREATE),
            ("FR-OT", "room", PermissionAction.VIEW),
            ("FR-OT", "room", PermissionAction.CONFIGURE),
            ("FR-OT", "room", PermissionAction.UPDATE),
            ("FR-OT", "surgery", PermissionAction.VIEW),
            ("FR-OT", "surgery", PermissionAction.CREATE),
            ("FR-OT", "surgery", PermissionAction.UPDATE),
            ("FR-OT", "surgery", PermissionAction.CANCEL),
            ("FR-OT", "consent", PermissionAction.APPROVE),
            ("FR-OT", "preop", PermissionAction.VIEW),
            ("FR-OT", "preop", PermissionAction.CREATE),
            ("FR-OT", "sterile_batch", PermissionAction.APPROVE),
            ("FR-OT", "checklist", PermissionAction.VIEW),
            ("FR-OT", "checklist", PermissionAction.UPDATE),
            ("FR-OT", "anaesthesia", PermissionAction.VIEW),
            ("FR-OT", "anaesthesia", PermissionAction.CREATE),
            ("FR-OT", "operative_note", PermissionAction.VIEW),
            ("FR-OT", "operative_note", PermissionAction.CREATE),
            ("FR-OT", "consumable", PermissionAction.CREATE),
            ("FR-OT", "charge", PermissionAction.CREATE),
            ("FR-OT", "recovery", PermissionAction.VIEW),
            ("FR-OT", "recovery", PermissionAction.UPDATE),
            ("FR-OT", "recovery", PermissionAction.RELEASE),
            ("FR-ICU", "occupancy", PermissionAction.VIEW),
            ("FR-ICU", "stay", PermissionAction.VIEW),
            ("FR-ICU", "stay", PermissionAction.CREATE),
            ("FR-ICU", "stay", PermissionAction.UPDATE),
            ("FR-ICU", "stay", PermissionAction.TRANSFER),
            ("FR-ICU", "stay", PermissionAction.RELEASE),
            ("FR-ICU", "flowsheet", PermissionAction.VIEW),
            ("FR-ICU", "flowsheet", PermissionAction.CREATE),
            ("FR-ICU", "device_reading", PermissionAction.VIEW),
            ("FR-ICU", "device_reading", PermissionAction.CREATE),
            ("FR-ICU", "note", PermissionAction.VIEW),
            ("FR-ICU", "note", PermissionAction.CREATE),
            ("FR-ICU", "escalation", PermissionAction.VIEW),
            ("FR-ICU", "escalation", PermissionAction.CREATE),
            ("FR-ICU", "escalation", PermissionAction.APPROVE),
            ("FR-POR", "own_records", PermissionAction.VIEW),
            ("FR-POR", "delegation", PermissionAction.APPROVE),
            ("FR-POR", "portal_access", PermissionAction.APPROVE),
            ("FR-SYS", "audit", PermissionAction.VIEW),
        ]
        perms: dict[tuple[str, str, str], Permission] = {}
        for mod, res, act in perm_defs:
            p, _ = Permission.objects.get_or_create(
                module_code=mod, resource_code=res, action=act
            )
            perms[(mod, res, act)] = p

        # Remove legacy DEPARTMENT-scoped bindings for R-05 on front-office/admin-read modules (CR-05)
        RolePermission.objects.filter(
            role=roles["R-05"],
            permission__module_code__in=["FR-PAT", "FR-APT", "FR-QUE", "FR-ADM"],
            scope_type=ScopeType.DEPARTMENT,
        ).delete()

        role_perm_matrix = [
            ("R-01", ("FR-ADM", "master_data", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "master_data", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "specializations", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "service_catalog", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "tariff", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "tariff_resolve", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "tariff", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "document_sequences", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ADM", "document_sequences", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IAM", "roles", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-IAM", "permissions", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-IAM", "users", PermissionAction.ADMINISTER_ACCESS), ScopeType.HOSPITAL),
            ("R-01", ("FR-BIL", "reconciliation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-BIL", "reconciliation", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-RX", "medicine", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-RX", "medicine", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-SYS", "audit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            # R-16 IT Admin (hospital-wide admin/master-data + IAM catalog)
            ("R-16", ("FR-ADM", "master_data", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-16", ("FR-ADM", "master_data", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-16", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-16", ("FR-ADM", "specializations", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-16", ("FR-ADM", "service_catalog", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-16", ("FR-ADM", "document_sequences", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-16", ("FR-ADM", "document_sequences", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-16", ("FR-IAM", "roles", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-16", ("FR-IAM", "permissions", PermissionAction.VIEW), ScopeType.HOSPITAL),
            # R-05 Receptionist: HOSPITAL scope strictly on FR-PAT / FR-APT / FR-QUE / FR-ADM:view (OD-05)
            ("R-05", ("FR-PAT", "patient", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-PAT", "patient", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-PAT", "patient", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-APT", "appointment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-APT", "appointment", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-APT", "appointment", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-APT", "appointment", PermissionAction.CANCEL), ScopeType.HOSPITAL),
            ("R-05", ("FR-QUE", "queue_token", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-QUE", "queue_token", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-QUE", "queue_token", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-QUE", "queue_token", PermissionAction.CANCEL), ScopeType.HOSPITAL),
            ("R-05", ("FR-ADM", "master_data", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-ADM", "specializations", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-ADM", "service_catalog", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-ADM", "tariff", PermissionAction.VIEW), ScopeType.HOSPITAL),
            # R-03 Doctor: remains strictly DEPARTMENT scoped
            ("R-03", ("FR-PAT", "patient", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-APT", "appointment", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-QUE", "queue_token", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-QUE", "queue_token", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OPD", "encounter", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OPD", "encounter", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OPD", "encounter", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "patient_timeline", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "allergy", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "allergy", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "diagnosis", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "diagnosis", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "clinical_note", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "clinical_note", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-EMR", "clinical_note", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-EMR", "patient_timeline", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-EMR", "allergy", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-EMR", "diagnosis", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-EMR", "clinical_note", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "assessment", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "worklist", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "assessment", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "assessment", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "assessment", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-01", ("FR-NUR", "assessment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "care_plan", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "care_plan", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "care_plan", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "mar", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "mar", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "intake_output", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "handover", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "senior_approval", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-01", ("FR-NUR", "senior_approval", PermissionAction.REJECT), ScopeType.HOSPITAL),
            ("R-02", ("FR-NUR", "assessment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-NUR", "care_plan", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-NUR", "mar", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-NUR", "intake_output", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-NUR", "handover", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-03", ("FR-NUR", "care_plan", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "care_plan", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "care_plan", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "mar", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "mar", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "mar", PermissionAction.ADMINISTER), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "intake_output", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "intake_output", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "handover", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "senior_approval", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-NUR", "senior_approval", PermissionAction.REJECT), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "care_plan", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "care_plan", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "care_plan", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "mar", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "mar", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "mar", PermissionAction.ADMINISTER), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "intake_output", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "intake_output", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "handover", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "handover", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-NUR", "handover", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RX", "medicine", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RX", "prescription", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RX", "prescription", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RX", "prescription", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RX", "prescription", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RX", "prescription", PermissionAction.CANCEL), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ADM", "specializations", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ADM", "service_catalog", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-07", ("FR-LAB", "lab_result", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-08", ("FR-LAB", "lab_result", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_test", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_order", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_order", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_order", PermissionAction.CANCEL), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_report", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_critical", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-LAB", "lab_critical", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RAD", "procedure", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RAD", "order", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RAD", "order", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-RAD", "report", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "procedure", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "procedure", PermissionAction.CONFIGURE), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "order", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "order", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "order", PermissionAction.CANCEL), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "report", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "report", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "report", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "report", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-09", ("FR-RAD", "report", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-06", ("FR-PHM", "dispensation", PermissionAction.DISPENSE), ScopeType.DEPARTMENT),
            ("R-06", ("FR-RX", "medicine", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-06", ("FR-RX", "prescription", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-10", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-ADM", "service_catalog", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-ADM", "tariff", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-ADM", "tariff_resolve", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-BIL", "charge", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-BIL", "charge", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-10", ("FR-BIL", "reconciliation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-BIL", "reconciliation", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-10", ("FR-BIL", "invoice", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-BIL", "invoice", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-10", ("FR-BIL", "invoice", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-10", ("FR-PAY", "payment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-PAY", "payment", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-10", ("FR-PAY", "refund", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-PAY", "refund", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-10", ("FR-PAY", "refund", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-11", ("FR-ADM", "tariff", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-ADM", "tariff_resolve", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-BIL", "charge", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-BIL", "invoice", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "payment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "refund", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "refund", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "refund", PermissionAction.REJECT), ScopeType.HOSPITAL),
            ("R-12", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-POR", "delegation", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-01", ("FR-POR", "portal_access", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-05", ("FR-POR", "delegation", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-05", ("FR-POR", "portal_access", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-14", ("FR-POR", "own_records", PermissionAction.VIEW), ScopeType.SELF),
            ("R-15", ("FR-IAM", "roles", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-IAM", "permissions", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-BIL", "charge", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-BIL", "invoice", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-PAY", "payment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-PAY", "refund", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-SYS", "audit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            # FR-BED: Ward & Bed Management
            ("R-01", ("FR-BED", "ward", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "ward", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "bed", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "bed", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "bed", PermissionAction.ALLOCATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "bed", PermissionAction.TRANSFER), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "bed", PermissionAction.RELEASE), ScopeType.HOSPITAL),
            ("R-01", ("FR-BED", "bed", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-02", ("FR-BED", "ward", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-BED", "bed", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-03", ("FR-BED", "ward", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-BED", "bed", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-BED", "bed", PermissionAction.ALLOCATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-BED", "bed", PermissionAction.TRANSFER), ScopeType.DEPARTMENT),
            ("R-03", ("FR-BED", "bed", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-BED", "ward", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-BED", "bed", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-BED", "bed", PermissionAction.ALLOCATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-BED", "bed", PermissionAction.TRANSFER), ScopeType.DEPARTMENT),
            ("R-04", ("FR-BED", "bed", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-BED", "bed", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-05", ("FR-BED", "ward", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-BED", "bed", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-BED", "bed", PermissionAction.ALLOCATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-BED", "bed", PermissionAction.TRANSFER), ScopeType.HOSPITAL),
            # FR-IPD: Inpatient Management
            ("R-01", ("FR-IPD", "admission", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "admission", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "admission", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "admission", PermissionAction.TRANSFER), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "admission", PermissionAction.RELEASE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "progress_note", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "order", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "order", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-IPD", "charge", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-02", ("FR-IPD", "admission", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-03", ("FR-IPD", "admission", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "admission", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "admission", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "admission", PermissionAction.TRANSFER), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "admission", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "progress_note", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "order", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "order", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-IPD", "charge", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-IPD", "admission", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-IPD", "admission", PermissionAction.TRANSFER), ScopeType.DEPARTMENT),
            ("R-04", ("FR-IPD", "progress_note", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-IPD", "order", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-IPD", "charge", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-05", ("FR-IPD", "admission", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-IPD", "admission", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-10", ("FR-IPD", "admission", PermissionAction.VIEW), ScopeType.HOSPITAL),
            # FR-ER: Emergency & Casualty
            ("R-01", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "visit", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "visit", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "triage", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "triage", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "assessment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "assessment", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "stat_order", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "stat_order", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "stat_order", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "billing_exception", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "billing_exception", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "billing_exception", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "reconciliation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "reconciliation", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "reconciliation", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ER", "disposition", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-02", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ER", "triage", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ER", "assessment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ER", "stat_order", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ER", "billing_exception", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ER", "reconciliation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-03", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "visit", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "visit", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "triage", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "triage", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "assessment", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "assessment", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "stat_order", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "stat_order", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "stat_order", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "billing_exception", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "billing_exception", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "billing_exception", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "reconciliation", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "reconciliation", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "reconciliation", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ER", "disposition", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "visit", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "visit", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "triage", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "triage", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "assessment", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "assessment", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "stat_order", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "billing_exception", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "billing_exception", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "reconciliation", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ER", "reconciliation", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-05", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-ER", "visit", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-ER", "reconciliation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-05", ("FR-ER", "reconciliation", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-05", ("FR-ER", "reconciliation", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-10", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-ER", "billing_exception", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ER", "visit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ER", "triage", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ER", "assessment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ER", "stat_order", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ER", "billing_exception", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ER", "reconciliation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "room", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "room", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "room", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "surgery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "surgery", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "surgery", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "surgery", PermissionAction.CANCEL), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "consent", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "preop", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "preop", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "sterile_batch", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "checklist", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "checklist", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "anaesthesia", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "anaesthesia", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "operative_note", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "operative_note", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "consumable", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "charge", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "recovery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "recovery", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-OT", "recovery", PermissionAction.RELEASE), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "room", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "surgery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "preop", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "checklist", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "anaesthesia", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "operative_note", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-OT", "recovery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-03", ("FR-OT", "room", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "surgery", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "surgery", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "surgery", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "surgery", PermissionAction.CANCEL), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "consent", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "preop", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "preop", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "sterile_batch", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "checklist", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "checklist", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "anaesthesia", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "anaesthesia", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "operative_note", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "operative_note", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "consumable", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "charge", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "recovery", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "recovery", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-OT", "recovery", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "room", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "room", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "surgery", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "consent", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "preop", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "preop", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "sterile_batch", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "checklist", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "checklist", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "anaesthesia", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "operative_note", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "consumable", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "recovery", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-OT", "recovery", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-10", ("FR-OT", "room", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-OT", "surgery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-OT", "charge", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "room", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "surgery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "preop", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "checklist", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "anaesthesia", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "operative_note", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-OT", "recovery", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "occupancy", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "stay", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "stay", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "stay", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "stay", PermissionAction.TRANSFER), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "stay", PermissionAction.RELEASE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "flowsheet", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "flowsheet", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "device_reading", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "device_reading", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "note", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "note", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "escalation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "escalation", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-01", ("FR-ICU", "escalation", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-02", ("FR-ICU", "occupancy", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ICU", "stay", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ICU", "flowsheet", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ICU", "device_reading", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ICU", "note", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-02", ("FR-ICU", "escalation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-03", ("FR-ICU", "occupancy", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "stay", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "stay", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "stay", PermissionAction.UPDATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "stay", PermissionAction.TRANSFER), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "stay", PermissionAction.RELEASE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "flowsheet", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "flowsheet", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "device_reading", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "device_reading", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "note", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "note", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "escalation", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "escalation", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-03", ("FR-ICU", "escalation", PermissionAction.APPROVE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "occupancy", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "stay", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "flowsheet", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "flowsheet", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "device_reading", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "device_reading", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "note", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "note", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "escalation", PermissionAction.VIEW), ScopeType.DEPARTMENT),
            ("R-04", ("FR-ICU", "escalation", PermissionAction.CREATE), ScopeType.DEPARTMENT),
            ("R-10", ("FR-ICU", "occupancy", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-10", ("FR-ICU", "stay", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ICU", "occupancy", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ICU", "stay", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ICU", "flowsheet", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ICU", "device_reading", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ICU", "note", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-ICU", "escalation", PermissionAction.VIEW), ScopeType.HOSPITAL),
        ]
        for role_code, perm_key, scope_type in role_perm_matrix:
            RolePermission.objects.get_or_create(
                role=roles[role_code],
                permission=perms[perm_key],
                scope_type=scope_type,
            )

        # 7. Synthetic Service Catalog & INR Tariffs
        services_data = [
            ("CONS-OPD-GEN", "General Medicine OPD Consultation", "CONSULTATION", "OPD-GEN", Decimal("500.00")),
            ("LAB-CBC", "Complete Blood Count (CBC)", "LABORATORY", "LAB", Decimal("350.00")),
            ("LAB-LFT", "Liver Function Test (LFT)", "LABORATORY", "LAB", Decimal("750.00")),
            ("RAD-XR-CHEST", "Chest X-ray", "RADIOLOGY", "RAD", Decimal("500.00")),
        ]
        services_by_code: dict[str, ServiceCatalog] = {}
        for svc_code, svc_name, cat, dept_code, price in services_data:
            svc, _ = ServiceCatalog.objects.get_or_create(
                service_code=svc_code,
                defaults={
                    "name": svc_name,
                    "service_category": cat,
                    "department": departments[dept_code],
                    "is_active": True,
                },
            )
            services_by_code[svc_code] = svc
            Tariff.objects.get_or_create(
                service=svc,
                payer_category="SELF_PAY",
                defaults={
                    "unit_price": price,
                    "effective_from": now,
                    "is_active": True,
                },
            )

        # 8. Synthetic System Configuration
        SystemConfiguration.objects.get_or_create(
            config_key="nextcare.locale",
            defaults={
                "config_value": {"currency": "INR", "timezone": "Asia/Kolkata", "synthetic_demo": True},
                "description": "Single-hospital locale settings",
                "effective_from": now,
                "is_active": True,
            },
        )
        SystemConfiguration.objects.get_or_create(
            config_key="sys.idempotency_lease_seconds",
            defaults={
                "config_value": {"seconds": 30},
                "description": "Development request idempotency lease TTL in seconds (POL-13)",
                "effective_from": now,
                "is_active": True,
            },
        )
        SystemConfiguration.objects.get_or_create(
            config_key="sys.idempotency_retention_days",
            defaults={
                "config_value": {"days": 30},
                "description": "Request idempotency retention period in days (POL-13)",
                "effective_from": now,
                "is_active": True,
            },
        )
        SystemConfiguration.objects.get_or_create(
            config_key="queue.approved_counters",
            defaults={
                "config_value": {
                    "OPD-GEN": ["OPD Room 1", "Counter 1"],
                    "REC": ["Reception Desk 1"],
                    "synthetic_demo": True,
                },
                "description": "Development-only approved counter/room allow-list (POL-08; not production policy)",
                "effective_from": now,
                "is_active": True,
            },
        )
        SystemConfiguration.objects.get_or_create(
            config_key="billing.registration_fee_enabled",
            defaults={
                "config_value": {"enabled": False, "service_code": "REG-OPD-CARD"},
                "description": "Development-only optional registration fee policy (POL-02; disabled by default)",
                "effective_from": now,
                "is_active": True,
            },
        )
        SystemConfiguration.objects.get_or_create(
            config_key="er.triage_priority_policy",
            defaults={
                "config_value": {
                    "category_priority_map": {
                        "red": 1,
                        "orange": 2,
                        "yellow": 3,
                        "green": 4,
                        "black": 5,
                    },
                    "allow_manual_priority_override": False,
                },
                "description": "Emergency triage category-to-priority mapping (FR-ER)",
                "effective_from": now,
                "is_active": True,
            },
        )

        # 9. Synthetic Users (never overwrite existing passwords or manually edited users)
        def _ensure_user(
            *,
            username: str,
            first_name: str,
            last_name: str,
            identity_type: str,
            account_state: str,
            is_active: bool,
            is_staff: bool = False,
        ) -> User:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "identity_type": identity_type,
                    "account_state": account_state,
                    "is_active": is_active,
                    "is_staff": is_staff,
                    "is_superuser": False,
                },
            )
            if created:
                user.set_password(dev_password)
                user.save(update_fields=["password"])
            return user

        admin_user = _ensure_user(
            username="demo.admin",
            first_name="Demo",
            last_name="Administrator",
            identity_type=IdentityType.STAFF,
            account_state=AccountState.ACTIVE,
            is_active=True,
            is_staff=True,
        )

        demo_doctor_user = _ensure_user(
            username="demo.doctor",
            first_name="Demo",
            last_name="Clinician",
            identity_type=IdentityType.STAFF,
            account_state=AccountState.ACTIVE,
            is_active=True,
        )
        staff_accounts = [
            (admin_user, "R-01", None, ["administration", "ipd", "emergency", "operation-theatre", "icu"]),
            (
                _ensure_user(
                    username="demo.reception",
                    first_name="Demo",
                    last_name="Receptionist",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-05",
                departments["REC"],
                ["reception", "ipd", "emergency"],
            ),
            (
                demo_doctor_user,
                "R-03",
                departments["OPD-GEN"],
                ["doctor", "emergency", "ipd", "operation-theatre", "icu"],
            ),
            (
                _ensure_user(
                    username="demo.nurse",
                    first_name="Demo",
                    last_name="Nurse",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-04",
                departments["OPD-GEN"],
                ["nursing", "ipd", "emergency", "operation-theatre", "icu"],
            ),
            (
                _ensure_user(
                    username="demo.labtech",
                    first_name="Demo",
                    last_name="LabTech",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-07",
                departments["LAB"],
                ["laboratory"],
            ),
            (
                _ensure_user(
                    username="demo.labapprover",
                    first_name="Demo",
                    last_name="LabApprover",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-08",
                departments["LAB"],
                ["laboratory"],
            ),
            (
                _ensure_user(
                    username="demo.pharmacist",
                    first_name="Demo",
                    last_name="Pharmacist",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-06",
                departments["PHM"],
                ["pharmacy"],
            ),
            (
                _ensure_user(
                    username="demo.billing",
                    first_name="Demo",
                    last_name="Billing",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-10",
                departments["BIL"],
                ["billing"],
            ),
            (
                _ensure_user(
                    username="demo.finance",
                    first_name="Demo",
                    last_name="Accountant",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-11",
                departments["BIL"],
                ["finance"],
            ),
            (
                _ensure_user(
                    username="demo.patient",
                    first_name="Demo",
                    last_name="Patient",
                    identity_type=IdentityType.PATIENT,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-14",
                None,
                ["patient"],
            ),
        ]

        for user_obj, role_code, dept_obj, portal_slugs in staff_accounts:
            user_role = UserRole.objects.filter(
                user=user_obj, role=roles[role_code], department=dept_obj, is_active=True
            ).first()
            if user_role is None:
                user_role = UserRole.objects.create(
                    user=user_obj,
                    role=roles[role_code],
                    department=dept_obj,
                    valid_from=now,
                    assigned_by=admin_user,
                    is_active=True,
                )
            for ws_slug in portal_slugs:
                if not WorkspaceGrant.objects.filter(
                    user_role=user_role,
                    workspace=workspaces[ws_slug],
                    revoked_at__isnull=True,
                ).exists():
                    WorkspaceGrant.objects.create(
                        user_role=user_role,
                        workspace=workspaces[ws_slug],
                        valid_from=now,
                        approved_by=admin_user,
                    )

        # 10. Synthetic Demo DoctorProfile & Monday-Saturday Fixed Schedules (SR-06)
        demo_doctor_profile, _ = DoctorProfile.objects.get_or_create(
            user=demo_doctor_user,
            defaults={
                "registration_number": "LKSH-DEMO-DOC-001",
                "department": departments["OPD-GEN"],
                "specialization": gen_med_spec,
                "default_service": services_by_code["CONS-OPD-GEN"],
                "consultation_duration_minutes": 15,
                "consultation_room_label": "OPD Room 1",
                "is_available_for_booking": True,
            },
        )
        demo_schedule_effective_from = date(2026, 12, 1)
        for weekday in range(1, 7):  # Monday (1) through Saturday (6); Sunday excluded
            if not DoctorSchedule.objects.filter(
                doctor=demo_doctor_profile,
                department=departments["OPD-GEN"],
                weekday=weekday,
            ).exists():
                DoctorSchedule.objects.create(
                    doctor=demo_doctor_profile,
                    department=departments["OPD-GEN"],
                    weekday=weekday,
                    start_time=time(9, 0),
                    end_time=time(17, 0),
                    slot_duration_minutes=15,
                    effective_from=demo_schedule_effective_from,
                    effective_to=None,
                    is_active=True,
                )

        # 11. Synthetic Demo Medicine Master (FR-RX / A6)
        from apps.prescriptions.models import Medicine, MedicineDosageForm

        demo_medicines = [
            {
                "medicine_code": "MED-PARA-500",
                "generic_name": "Paracetamol",
                "brand_name": "Calpol Demo 500",
                "strength": "500 mg",
                "dosage_form": MedicineDosageForm.TABLET,
                "applicable_routes": ["oral"],
                "default_route": "oral",
                "manufacturer": "Synthetic Demo Pharma",
                "schedule_category": "OTC",
            },
            {
                "medicine_code": "MED-AMOX-500",
                "generic_name": "Amoxicillin",
                "brand_name": "MoxDemo 500",
                "strength": "500 mg",
                "dosage_form": MedicineDosageForm.CAPSULE,
                "applicable_routes": ["oral"],
                "default_route": "oral",
                "manufacturer": "Synthetic Demo Pharma",
                "schedule_category": "H",
            },
            {
                "medicine_code": "MED-CETZ-10",
                "generic_name": "Cetirizine",
                "brand_name": "CetzDemo 10",
                "strength": "10 mg",
                "dosage_form": MedicineDosageForm.TABLET,
                "applicable_routes": ["oral"],
                "default_route": "oral",
                "manufacturer": "Synthetic Demo Pharma",
                "schedule_category": "H",
            },
            {
                "medicine_code": "MED-PANT-40",
                "generic_name": "Pantoprazole",
                "brand_name": "PanDemo 40",
                "strength": "40 mg",
                "dosage_form": MedicineDosageForm.TABLET,
                "applicable_routes": ["oral"],
                "default_route": "oral",
                "manufacturer": "Synthetic Demo Pharma",
                "schedule_category": "H",
            },
            {
                "medicine_code": "MED-SALB-100",
                "generic_name": "Salbutamol",
                "brand_name": "AsthaDemo Inhaler",
                "strength": "100 mcg/puff",
                "dosage_form": MedicineDosageForm.INHALER,
                "applicable_routes": ["inhalation"],
                "default_route": "inhalation",
                "manufacturer": "Synthetic Demo Pharma",
                "schedule_category": "H",
            },
        ]
        for med_spec in demo_medicines:
            Medicine.objects.get_or_create(
                medicine_code=med_spec["medicine_code"],
                defaults={
                    **med_spec,
                    "is_active": True,
                    "created_by": admin_user,
                    "updated_by": admin_user,
                },
            )

        from apps.operation_theatre.models import OtRoom, OtRoomStatus, OtRoomType

        OtRoom.objects.get_or_create(
            hospital=hospital,
            room_code="OT-1",
            defaults={
                "department": departments["OT"],
                "name": "Major Modular OT 1",
                "room_type": OtRoomType.MODULAR_LAMINAR,
                "floor_label": "Floor 1",
                "sterile_zone_certified": True,
                "status": OtRoomStatus.AVAILABLE,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )

        # 12. Synthetic Demo Wards, Rooms & Beds (FR-BED)
        from apps.beds.models import (
            Bed,
            BedStatus,
            BedType,
            Room,
            RoomType,
            Ward,
            WardGenderPolicy,
            WardType,
        )

        ward_gen, _ = Ward.objects.get_or_create(
            hospital=hospital,
            code="WARD-GEN",
            defaults={
                "department": departments["OPD-GEN"],
                "name": "General Medicine Ward",
                "ward_type": WardType.GENERAL,
                "floor_label": "Floor 2",
                "gender_policy": WardGenderPolicy.ANY,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        ward_emer, _ = Ward.objects.get_or_create(
            hospital=hospital,
            code="WARD-ER",
            defaults={
                "department": departments["EMER"],
                "name": "Emergency Observation Ward",
                "ward_type": WardType.EMERGENCY,
                "floor_label": "Ground Floor",
                "gender_policy": WardGenderPolicy.ANY,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        ward_icu, _ = Ward.objects.get_or_create(
            hospital=hospital,
            code="WARD-ICU",
            defaults={
                "department": departments["ICU"],
                "name": "Medical & Surgical ICU",
                "ward_type": WardType.ICU,
                "floor_label": "Floor 1",
                "gender_policy": WardGenderPolicy.ANY,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        room_gen_a, _ = Room.objects.get_or_create(
            ward=ward_gen,
            room_number="201-A",
            defaults={
                "hospital": hospital,
                "room_type": RoomType.GENERAL_BAY,
                "floor_label": "Floor 2",
                "bed_capacity": 4,
                "is_isolation_room": False,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        room_gen_iso, _ = Room.objects.get_or_create(
            ward=ward_gen,
            room_number="202-ISO",
            defaults={
                "hospital": hospital,
                "room_type": RoomType.ISOLATION_NEGATIVE,
                "floor_label": "Floor 2",
                "bed_capacity": 1,
                "is_isolation_room": True,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        room_er_obs, _ = Room.objects.get_or_create(
            ward=ward_emer,
            room_number="ER-OBS-1",
            defaults={
                "hospital": hospital,
                "room_type": RoomType.OBSERVATION_ER,
                "floor_label": "Ground Floor",
                "bed_capacity": 2,
                "is_isolation_room": False,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        room_icu_bay, _ = Room.objects.get_or_create(
            ward=ward_icu,
            room_number="ICU-BAY-1",
            defaults={
                "hospital": hospital,
                "room_type": RoomType.ICU_BAY,
                "floor_label": "Floor 1",
                "bed_capacity": 4,
                "is_isolation_room": False,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )
        for ward_obj, room_obj, bed_code, bed_label, bed_type, is_iso in [
            (ward_gen, room_gen_a, "BED-GEN-01", "Gen Bay Bed 1", BedType.STANDARD, False),
            (ward_gen, room_gen_a, "BED-GEN-02", "Gen Bay Bed 2", BedType.STANDARD, False),
            (ward_gen, room_gen_iso, "BED-ISO-01", "Isolation Bed 1", BedType.ELECTRIC, True),
            (ward_emer, room_er_obs, "BED-ER-01", "ER Observation 1", BedType.ER_TROLLEY, False),
            (ward_icu, room_icu_bay, "BED-ICU-01", "ICU Ventilator Bed 1", BedType.ICU_VENTILATOR, False),
            (ward_icu, room_icu_bay, "BED-ICU-02", "ICU Ventilator Bed 2", BedType.ICU_VENTILATOR, False),
        ]:
            Bed.objects.get_or_create(
                hospital=hospital,
                bed_code=bed_code,
                defaults={
                    "ward": ward_obj,
                    "room": room_obj,
                    "bed_label": bed_label,
                    "bed_type": bed_type,
                    "status": BedStatus.AVAILABLE,
                    "is_clean": True,
                    "is_isolation_bed": is_iso,
                    "created_by": admin_user,
                    "updated_by": admin_user,
                },
            )

        from apps.operation_theatre.models import OtRoom, OtRoomStatus, OtRoomType

        OtRoom.objects.get_or_create(
            hospital=hospital,
            room_code="OT-1",
            defaults={
                "department": departments["OT"],
                "name": "Major Modular OT 1",
                "room_type": OtRoomType.MODULAR_LAMINAR,
                "floor_label": "Floor 1",
                "sterile_zone_certified": True,
                "status": OtRoomStatus.AVAILABLE,
                "is_active": True,
                "created_by": admin_user,
                "updated_by": admin_user,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                "seed_demo completed: "
                f"roles={Role.objects.count()}, "
                f"workspaces={Workspace.objects.count()}, "
                f"departments={Department.objects.count()}, "
                f"users={User.objects.count()}, "
                f"grants={WorkspaceGrant.objects.filter(revoked_at__isnull=True).count()}, "
                f"doctor_profiles={DoctorProfile.objects.count()}, "
                f"doctor_schedules={DoctorSchedule.objects.count()}"
            )
        )
