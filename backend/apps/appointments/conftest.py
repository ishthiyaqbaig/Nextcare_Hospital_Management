import pytest
from django.apps import apps
from django.conf import settings
from django.core.management import call_command


@pytest.fixture(scope="session", autouse=True)
def ensure_appointments_test_migrations(django_db_setup, django_db_blocker):
    """Apply B-owned appointments and opd migrations on test DBs during isolated runs."""
    db_name = str(settings.DATABASES.get("default", {}).get("NAME", ""))
    if not apps.is_installed("apps.appointments") or not db_name.startswith("test_"):
        return
    with django_db_blocker.unblock():
        call_command("migrate", "opd", verbosity=0)
        call_command("migrate", "appointments", verbosity=0)
