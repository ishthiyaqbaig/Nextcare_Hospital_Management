import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("audit", "0003_audit_event_database_immutability"),
    ]

    operations = [
        migrations.CreateModel(
            name="SystemBackupRun",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("idempotency_key", models.CharField(max_length=180, unique=True)),
                ("trigger", models.CharField(choices=[("manual", "Manual"), ("scheduled", "Scheduled")], max_length=16)),
                ("status", models.CharField(choices=[("queued", "Queued"), ("running", "Running"), ("succeeded", "Succeeded"), ("failed", "Failed")], default="queued", max_length=16)),
                ("storage_alias", models.CharField(blank=True, default="", max_length=80)),
                ("object_name", models.CharField(blank=True, default="", max_length=500)),
                ("source_database", models.CharField(blank=True, default="", max_length=128)),
                ("byte_size", models.PositiveBigIntegerField(blank=True, null=True)),
                ("sha256", models.CharField(blank=True, default="", max_length=64)),
                ("authentication_tag", models.CharField(blank=True, default="", max_length=64)),
                ("document_manifest", models.JSONField(blank=True, default=list)),
                ("retention_expires_at", models.DateTimeField(blank=True, null=True)),
                ("last_verified_at", models.DateTimeField(blank=True, null=True)),
                ("verification_status", models.CharField(blank=True, default="pending", max_length=16)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("failure_code", models.CharField(blank=True, default="", max_length=80)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("requested_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="system_backup_runs", to=settings.AUTH_USER_MODEL)),
            ],
            options={"db_table": "sys_backup_runs", "ordering": ["-created_at", "id"]},
        ),
        migrations.AddIndex(
            model_name="systembackuprun",
            index=models.Index(fields=["status", "created_at"], name="idx_sys_backup_status"),
        ),
        migrations.CreateModel(
            name="SystemBackupSchedule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("schedule_key", models.CharField(default="default", max_length=40, unique=True)),
                ("enabled", models.BooleanField(default=False)),
                ("interval_seconds", models.PositiveIntegerField(blank=True, null=True)),
                ("retention_days", models.PositiveIntegerField(blank=True, null=True)),
                ("next_run_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("configured_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="system_backup_schedules", to=settings.AUTH_USER_MODEL)),
            ],
            options={"db_table": "sys_backup_schedules"},
        ),
        migrations.AddConstraint(
            model_name="systembackupschedule",
            constraint=models.CheckConstraint(condition=models.Q(("enabled", False), models.Q(("interval_seconds__gte", 60), ("interval_seconds__isnull", False)), _connector="OR"), name="ck_sys_backup_schedule_interval"),
        ),
        migrations.AddConstraint(
            model_name="systembackupschedule",
            constraint=models.CheckConstraint(condition=models.Q(("retention_days__isnull", True), ("retention_days__gte", 1), _connector="OR"), name="ck_sys_backup_schedule_retention"),
        ),
        migrations.CreateModel(
            name="SystemRestoreRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("idempotency_key", models.CharField(max_length=180, unique=True)),
                ("target_key", models.CharField(max_length=100)),
                ("status", models.CharField(choices=[("pending_approval", "Pending Approval"), ("approved", "Approved"), ("rejected", "Rejected"), ("running", "Running"), ("succeeded", "Succeeded"), ("failed", "Failed")], default="pending_approval", max_length=24)),
                ("approval_reason", models.CharField(blank=True, default="", max_length=500)),
                ("requested_at", models.DateTimeField(auto_now_add=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("verification_evidence", models.JSONField(blank=True, default=dict)),
                ("failure_code", models.CharField(blank=True, default="", max_length=80)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="system_restore_approvals", to=settings.AUTH_USER_MODEL)),
                ("backup", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="restore_requests", to="audit.systembackuprun")),
                ("requested_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="system_restore_requests", to=settings.AUTH_USER_MODEL)),
            ],
            options={"db_table": "sys_restore_requests", "ordering": ["-requested_at", "id"]},
        ),
        migrations.AddConstraint(
            model_name="systemrestorerequest",
            constraint=models.CheckConstraint(condition=models.Q(("approved_by__isnull", True), models.Q(("approved_by", models.F("requested_by")), _negated=True), _connector="OR"), name="ck_sys_restore_separate_approver"),
        ),
        migrations.AddIndex(
            model_name="systemrestorerequest",
            index=models.Index(fields=["status", "requested_at"], name="idx_sys_restore_status"),
        ),
    ]
