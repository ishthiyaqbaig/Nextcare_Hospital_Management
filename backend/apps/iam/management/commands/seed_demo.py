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
            ("LAB_ORDER", "LAB"),
            ("RAD_ORDER", "RAD"),
            ("RAD_REPORT", "RADR"),
            ("PRESCRIPTION", "RX"),
            ("INVOICE", "INV"),
            ("PAYMENT", "PAY"),
            ("RECEIPT", "RCP"),
            ("NURSING_ASSESSMENT", "NUR"),
            ("REFUND", "RFD"),
            ("EMPLOYEE", "EMP"),
            ("RECRUITMENT", "REQ"),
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
            ("FR-RX", "medicine", PermissionAction.VIEW),
            ("FR-RX", "medicine", PermissionAction.CONFIGURE),
            ("FR-RX", "prescription", PermissionAction.VIEW),
            ("FR-RX", "prescription", PermissionAction.CREATE),
            ("FR-RX", "prescription", PermissionAction.UPDATE),
            ("FR-RX", "prescription", PermissionAction.APPROVE),
            ("FR-RX", "prescription", PermissionAction.CANCEL),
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
            ("FR-POR", "own_records", PermissionAction.VIEW),
            ("FR-SYS", "audit", PermissionAction.VIEW),
            ("FR-HR", "employee", PermissionAction.VIEW),
            ("FR-HR", "employee", PermissionAction.CREATE),
            ("FR-HR", "employee", PermissionAction.UPDATE),
            ("FR-HR", "employee_confidential", PermissionAction.VIEW),
            ("FR-HR", "master_data", PermissionAction.VIEW),
            ("FR-HR", "master_data", PermissionAction.CONFIGURE),
            ("FR-HR", "document", PermissionAction.VIEW),
            ("FR-HR", "document", PermissionAction.CREATE),
            ("FR-HR", "credential", PermissionAction.VIEW),
            ("FR-HR", "credential", PermissionAction.CREATE),
            ("FR-HR", "credential", PermissionAction.APPROVE),
            ("FR-HR", "recruitment", PermissionAction.VIEW),
            ("FR-HR", "recruitment", PermissionAction.CREATE),
            ("FR-HR", "recruitment", PermissionAction.UPDATE),
            ("FR-HR", "recruitment", PermissionAction.APPROVE),
            ("FR-HR", "onboarding", PermissionAction.VIEW),
            ("FR-HR", "onboarding", PermissionAction.UPDATE),
            ("FR-HR", "leave_record", PermissionAction.VIEW),
            ("FR-HR", "leave_record", PermissionAction.CREATE),
            ("FR-HR", "leave_record", PermissionAction.UPDATE),
            ("FR-HR", "performance", PermissionAction.VIEW),
            ("FR-HR", "performance", PermissionAction.CREATE),
            ("FR-ATT", "attendance", PermissionAction.VIEW),
            ("FR-ATT", "attendance", PermissionAction.CREATE),
            ("FR-ATT", "attendance", PermissionAction.UPDATE),
            ("FR-ATT", "attendance", PermissionAction.APPROVE),
            ("FR-ATT", "shift", PermissionAction.VIEW),
            ("FR-ATT", "shift", PermissionAction.CONFIGURE),
            ("FR-ATT", "shift_assignment", PermissionAction.VIEW),
            ("FR-ATT", "shift_assignment", PermissionAction.CREATE),
            ("FR-ATT", "shift_assignment", PermissionAction.CANCEL),
            ("FR-ATT", "report", PermissionAction.VIEW),
            ("FR-HSK", "master_data", PermissionAction.VIEW),
            ("FR-HSK", "master_data", PermissionAction.CONFIGURE),
            ("FR-HSK", "schedule", PermissionAction.VIEW),
            ("FR-HSK", "schedule", PermissionAction.CREATE),
            ("FR-HSK", "task", PermissionAction.VIEW),
            ("FR-HSK", "task", PermissionAction.CREATE),
            ("FR-HSK", "task", PermissionAction.ALLOCATE),
            ("FR-HSK", "task", PermissionAction.UPDATE),
            ("FR-HSK", "task", PermissionAction.APPROVE),
            ("FR-HSK", "incident", PermissionAction.VIEW),
            ("FR-HSK", "incident", PermissionAction.CREATE),
            ("FR-HSK", "incident", PermissionAction.UPDATE),
            ("FR-HSK", "linen", PermissionAction.VIEW),
            ("FR-HSK", "linen", PermissionAction.CREATE),
            ("FR-HSK", "linen", PermissionAction.APPROVE),
            ("FR-HSK", "laundry", PermissionAction.VIEW),
            ("FR-HSK", "laundry", PermissionAction.UPDATE),
            ("FR-HSK", "report", PermissionAction.VIEW),
            ("FR-CSSD", "dashboard", PermissionAction.VIEW),
            ("FR-CSSD", "master_data", PermissionAction.VIEW),
            ("FR-CSSD", "master_data", PermissionAction.CONFIGURE),
            ("FR-CSSD", "receipt", PermissionAction.VIEW),
            ("FR-CSSD", "receipt", PermissionAction.CREATE),
            ("FR-CSSD", "decontamination", PermissionAction.VIEW),
            ("FR-CSSD", "decontamination", PermissionAction.UPDATE),
            ("FR-CSSD", "packaging", PermissionAction.VIEW),
            ("FR-CSSD", "packaging", PermissionAction.CREATE),
            ("FR-CSSD", "sterilization", PermissionAction.VIEW),
            ("FR-CSSD", "sterilization", PermissionAction.CREATE),
            ("FR-CSSD", "sterilization", PermissionAction.UPDATE),
            ("FR-CSSD", "sterilization", PermissionAction.RELEASE),
            ("FR-CSSD", "distribution", PermissionAction.VIEW),
            ("FR-CSSD", "distribution", PermissionAction.CREATE),
            ("FR-CSSD", "recall", PermissionAction.VIEW),
            ("FR-CSSD", "recall", PermissionAction.APPROVE),
            ("FR-CSSD", "traceability", PermissionAction.VIEW),
            ("FR-PRL", "master_data", PermissionAction.VIEW),
            ("FR-PRL", "master_data", PermissionAction.CONFIGURE),
            ("FR-PRL", "profile", PermissionAction.VIEW),
            ("FR-PRL", "profile", PermissionAction.CREATE),
            ("FR-PRL", "compensation", PermissionAction.VIEW),
            ("FR-PRL", "compensation", PermissionAction.UPDATE),
            ("FR-PRL", "payroll_run", PermissionAction.VIEW),
            ("FR-PRL", "payroll_run", PermissionAction.CREATE),
            ("FR-PRL", "payroll_run", PermissionAction.UPDATE),
            ("FR-PRL", "payroll_run", PermissionAction.APPROVE),
            ("FR-PRL", "payroll_run", PermissionAction.REJECT),
            ("FR-PRL", "payslip", PermissionAction.VIEW),
            ("FR-PRL", "payment", PermissionAction.VIEW),
            ("FR-PRL", "payment", PermissionAction.CREATE),
            ("FR-PRL", "report", PermissionAction.VIEW),
            # FR-FIN permission catalog. Role/scope bindings remain explicit IAM configuration.
            ("FR-FIN", "account", PermissionAction.VIEW),
            ("FR-FIN", "account", PermissionAction.CONFIGURE),
            ("FR-FIN", "period", PermissionAction.VIEW),
            ("FR-FIN", "period", PermissionAction.CONFIGURE),
            ("FR-FIN", "journal_entry", PermissionAction.VIEW),
            ("FR-FIN", "journal_entry", PermissionAction.CREATE),
            ("FR-FIN", "journal_entry", PermissionAction.UPDATE),
            ("FR-FIN", "journal_entry", PermissionAction.APPROVE),
            ("FR-FIN", "report", PermissionAction.VIEW),
            ("FR-AST", "master_data", PermissionAction.VIEW),
            ("FR-AST", "master_data", PermissionAction.CONFIGURE),
            ("FR-AST", "asset", PermissionAction.VIEW),
            ("FR-AST", "asset", PermissionAction.CREATE),
            ("FR-AST", "asset", PermissionAction.UPDATE),
            ("FR-AST", "transfer", PermissionAction.VIEW),
            ("FR-AST", "transfer", PermissionAction.CREATE),
            ("FR-AST", "transfer", PermissionAction.UPDATE),
            ("FR-AST", "transfer", PermissionAction.APPROVE),
            ("FR-AST", "maintenance", PermissionAction.VIEW),
            ("FR-AST", "maintenance", PermissionAction.CREATE),
            ("FR-AST", "maintenance", PermissionAction.UPDATE),
            ("FR-AST", "calibration", PermissionAction.VIEW),
            ("FR-AST", "calibration", PermissionAction.CREATE),
            ("FR-AST", "contract", PermissionAction.VIEW),
            ("FR-AST", "contract", PermissionAction.CREATE),
            ("FR-AST", "verification", PermissionAction.VIEW),
            ("FR-AST", "verification", PermissionAction.CREATE),
            ("FR-AST", "disposal", PermissionAction.VIEW),
            ("FR-AST", "disposal", PermissionAction.CREATE),
            ("FR-AST", "disposal", PermissionAction.APPROVE),
            ("FR-AST", "report", PermissionAction.VIEW),
            ("FR-DIE", "master_data", PermissionAction.VIEW),
            ("FR-DIE", "master_data", PermissionAction.CONFIGURE),
            ("FR-DIE", "dietary_profile", PermissionAction.VIEW),
            ("FR-DIE", "dietary_profile", PermissionAction.CREATE),
            ("FR-DIE", "diet_order", PermissionAction.VIEW),
            ("FR-DIE", "diet_order", PermissionAction.CREATE),
            ("FR-DIE", "diet_order", PermissionAction.UPDATE),
            ("FR-DIE", "meal_schedule", PermissionAction.VIEW),
            ("FR-DIE", "meal_schedule", PermissionAction.CREATE),
            ("FR-DIE", "menu", PermissionAction.VIEW),
            ("FR-DIE", "menu", PermissionAction.CONFIGURE),
            ("FR-DIE", "kitchen", PermissionAction.VIEW),
            ("FR-DIE", "kitchen", PermissionAction.CREATE),
            ("FR-DIE", "kitchen", PermissionAction.UPDATE),
            ("FR-DIE", "quality", PermissionAction.VIEW),
            ("FR-DIE", "quality", PermissionAction.CREATE),
            ("FR-DIE", "delivery", PermissionAction.VIEW),
            ("FR-DIE", "delivery", PermissionAction.CREATE),
            ("FR-DIE", "delivery", PermissionAction.UPDATE),
            ("FR-DIE", "wastage", PermissionAction.VIEW),
            ("FR-DIE", "wastage", PermissionAction.CREATE),
            ("FR-DIE", "report", PermissionAction.VIEW),
            ("FR-AMB", "dashboard", PermissionAction.VIEW),
            ("FR-AMB", "master_data", PermissionAction.VIEW),
            ("FR-AMB", "master_data", PermissionAction.CONFIGURE),
            ("FR-AMB", "fleet", PermissionAction.VIEW),
            ("FR-AMB", "fleet", PermissionAction.CREATE),
            ("FR-AMB", "fleet", PermissionAction.UPDATE),
            ("FR-AMB", "driver", PermissionAction.VIEW),
            ("FR-AMB", "driver", PermissionAction.CREATE),
            ("FR-AMB", "driver", PermissionAction.UPDATE),
            ("FR-AMB", "request", PermissionAction.VIEW),
            ("FR-AMB", "request", PermissionAction.CREATE),
            ("FR-AMB", "request", PermissionAction.UPDATE),
            ("FR-AMB", "dispatch", PermissionAction.VIEW),
            ("FR-AMB", "dispatch", PermissionAction.CREATE),
            ("FR-AMB", "trip", PermissionAction.VIEW),
            ("FR-AMB", "trip", PermissionAction.CREATE),
            ("FR-AMB", "trip", PermissionAction.UPDATE),
            ("FR-AMB", "transport", PermissionAction.VIEW),
            ("FR-AMB", "transport", PermissionAction.CREATE),
            ("FR-AMB", "transport", PermissionAction.UPDATE),
            ("FR-AMB", "location", PermissionAction.VIEW),
            ("FR-AMB", "location", PermissionAction.CREATE),
            ("FR-AMB", "equipment", PermissionAction.VIEW),
            ("FR-AMB", "equipment", PermissionAction.CREATE),
            ("FR-AMB", "equipment", PermissionAction.UPDATE),
            ("FR-AMB", "expense", PermissionAction.VIEW),
            ("FR-AMB", "expense", PermissionAction.CREATE),
            ("FR-AMB", "maintenance", PermissionAction.VIEW),
            ("FR-AMB", "maintenance", PermissionAction.CREATE),
            ("FR-AMB", "maintenance", PermissionAction.UPDATE),
            ("FR-AMB", "maintenance", PermissionAction.APPROVE),
            ("FR-AMB", "compliance", PermissionAction.VIEW),
            ("FR-AMB", "compliance", PermissionAction.CREATE),
            ("FR-AMB", "compliance", PermissionAction.UPDATE),
            ("FR-AMB", "report", PermissionAction.VIEW),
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
            ("R-11", ("FR-FIN", "account", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-FIN", "period", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-FIN", "journal_entry", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-FIN", "report", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "payment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "refund", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "refund", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-11", ("FR-PAY", "refund", PermissionAction.REJECT), ScopeType.HOSPITAL),
            ("R-12", ("FR-ADM", "departments", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "employee", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "employee", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "employee", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "employee_confidential", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "master_data", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "master_data", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "document", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "document", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "credential", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "credential", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "credential", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "recruitment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "recruitment", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "recruitment", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "recruitment", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "onboarding", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "onboarding", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "leave_record", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "leave_record", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "leave_record", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "performance", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-HR", "performance", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "attendance", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "attendance", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "attendance", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "attendance", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "shift", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "shift", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "shift_assignment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "shift_assignment", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "shift_assignment", PermissionAction.CANCEL), ScopeType.HOSPITAL),
            ("R-12", ("FR-ATT", "report", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "master_data", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "master_data", PermissionAction.CONFIGURE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "profile", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "profile", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "compensation", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "compensation", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payroll_run", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payroll_run", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payroll_run", PermissionAction.UPDATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payroll_run", PermissionAction.APPROVE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payroll_run", PermissionAction.REJECT), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payslip", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "payment", PermissionAction.CREATE), ScopeType.HOSPITAL),
            ("R-12", ("FR-PRL", "report", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-14", ("FR-POR", "own_records", PermissionAction.VIEW), ScopeType.SELF),
            ("R-15", ("FR-IAM", "roles", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-IAM", "permissions", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-BIL", "charge", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-BIL", "invoice", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-PAY", "payment", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-PAY", "refund", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-SYS", "audit", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-AST", "asset", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-DIE", "diet_order", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-DIE", "report", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-AST", "report", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-AMB", "dashboard", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-AMB", "fleet", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-AMB", "trip", PermissionAction.VIEW), ScopeType.HOSPITAL),
            ("R-15", ("FR-AMB", "report", PermissionAction.VIEW), ScopeType.HOSPITAL),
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
            # Tariffs have no uniqueness constraint; old development databases may
            # contain multiple rows for a service/payer pair. Reuse an existing
            # tariff without changing financial data, and create only when absent.
            existing_tariff = Tariff.objects.filter(
                service=svc, payer_category="SELF_PAY"
            ).order_by("effective_from", "id").first()
            if existing_tariff is None:
                Tariff.objects.create(
                    service=svc,
                    payer_category="SELF_PAY",
                    unit_price=price,
                    effective_from=now,
                    is_active=True,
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
            (admin_user, "R-01", None, ["administration"]),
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
                ["reception"],
            ),
            (
                demo_doctor_user,
                "R-03",
                departments["OPD-GEN"],
                ["doctor", "emergency"],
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
                ["nursing"],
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
                    username="demo.hr",
                    first_name="Demo",
                    last_name="HRManager",
                    identity_type=IdentityType.STAFF,
                    account_state=AccountState.ACTIVE,
                    is_active=True,
                ),
                "R-12",
                departments["ADM"],
                ["hrms"],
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
