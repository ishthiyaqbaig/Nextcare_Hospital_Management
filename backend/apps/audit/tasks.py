from celery import shared_task
from django.utils import timezone

from apps.common.audit import record_audit_event

from .backup_services import enqueue_due_backup, run_backup, run_restore, verify_backup
from .models import SystemBackupRun


@shared_task(name="apps.audit.tasks.run_system_backup")
def run_system_backup(run_id):
    return str(run_backup(run_id).id)


@shared_task(name="apps.audit.tasks.verify_system_backup")
def verify_system_backup(run_id, actor_user_id):
    run = SystemBackupRun.objects.select_related("requested_by").get(id=run_id)
    actor = None
    try:
        from apps.iam.models import User

        actor = User.objects.get(id=actor_user_id)
        return verify_backup(run, actor_user=actor)
    except Exception as exc:
        run.refresh_from_db()
        run.verification_status = "failed"
        run.last_verified_at = timezone.now()
        run.failure_code = str(getattr(exc, "code", "FR_SYS_BACKUP_VERIFICATION_FAILED"))[:80]
        run.save(update_fields=["verification_status", "last_verified_at", "failure_code"])
        record_audit_event(
            actor_user=actor or run.requested_by,
            action="sys.backup.verification_failed",
            module_code="FR-SYS",
            resource_type="SystemBackupRun",
            resource_id=run.id,
            outcome="failure",
            after_snapshot={"failure_code": run.failure_code},
        )
        raise


@shared_task(name="apps.audit.tasks.run_system_restore")
def run_system_restore(restore_request_id):
    return str(run_restore(restore_request_id).id)


@shared_task(name="apps.audit.tasks.enqueue_due_fr_sys_backup")
def enqueue_due_fr_sys_backup():
    run = enqueue_due_backup()
    return str(run.id) if run else None
