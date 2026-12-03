from celery import shared_task


@shared_task(name="apps.common.tasks.ping")
def ping() -> str:
    """Smoke task for Celery worker verification."""
    return "pong"
