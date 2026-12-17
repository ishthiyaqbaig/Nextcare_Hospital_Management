import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("administration", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ReportExportRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("export_number", models.CharField(max_length=40, unique=True)),
                (
                    "report_key",
                    models.CharField(
                        choices=[
                            ("dashboard", "Role-Scoped Management Dashboard"),
                            (
                                "patient_volumes",
                                "Patient Registration & Visit Volumes",
                            ),
                            (
                                "clinical_volumes",
                                "OPD / IPD / Emergency Volumes",
                            ),
                            ("appointments", "Appointment Status & Queue"),
                            ("bed_occupancy", "Bed Occupancy & Transfers"),
                            ("lab_volumes", "Lab Investigation Volumes"),
                            ("pharmacy_stock", "Pharmacy & Stock Metrics"),
                            (
                                "financial_summary",
                                "Revenue, Collections, Refunds & Receivables",
                            ),
                            (
                                "department_summaries",
                                "Department Summaries & Operational Indicators",
                            ),
                            (
                                "patient_drilldown",
                                "Authorized Patient-Level Drilldown",
                            ),
                        ],
                        db_index=True,
                        max_length=40,
                    ),
                ),
                (
                    "export_format",
                    models.CharField(
                        choices=[("pdf", "PDF"), ("xlsx", "Excel (XLSX)")],
                        max_length=10,
                    ),
                ),
                ("date_from", models.DateField()),
                ("date_to", models.DateField()),
                ("actor_role_code", models.CharField(max_length=16)),
                ("includes_patient_data", models.BooleanField(default=False)),
                (
                    "source_status",
                    models.CharField(
                        choices=[
                            ("complete", "Complete"),
                            ("partial", "Partial"),
                            ("unavailable", "Unavailable"),
                        ],
                        default="complete",
                        max_length=20,
                    ),
                ),
                ("filter_snapshot", models.JSONField(blank=True, default=dict)),
                ("row_count", models.PositiveIntegerField(default=0)),
                ("byte_size", models.PositiveIntegerField()),
                ("file_sha256", models.CharField(max_length=64)),
                (
                    "exported_at",
                    models.DateTimeField(
                        db_index=True, default=django.utils.timezone.now
                    ),
                ),
                (
                    "department",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="report_exports",
                        to="administration.department",
                    ),
                ),
                (
                    "hospital",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="report_exports",
                        to="administration.hospitalprofile",
                    ),
                ),
                (
                    "requested_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="report_exports",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "rpt_export_records",
                "ordering": ["-exported_at", "id"],
                "indexes": [
                    models.Index(
                        fields=["hospital", "report_key", "exported_at"],
                        name="idx_rpt_exp_hosp_key_ts",
                    ),
                    models.Index(
                        fields=["requested_by", "exported_at"],
                        name="idx_rpt_exp_user_ts",
                    ),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("byte_size__gt", 0)),
                        name="ck_rpt_export_byte_size_positive",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("date_to__gte", models.F("date_from"))),
                        name="ck_rpt_export_date_range_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("file_sha256", ""), _negated=True),
                        name="ck_rpt_export_sha256_nonblank",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(
                                ("report_key", "patient_drilldown"), _negated=True
                            ),
                            ("includes_patient_data", True),
                            _connector="OR",
                        ),
                        name="ck_rpt_export_patient_drilldown_flag",
                    ),
                ],
            },
        ),
    ]
