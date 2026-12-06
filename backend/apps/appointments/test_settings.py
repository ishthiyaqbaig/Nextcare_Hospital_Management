from config.settings.test import *  # noqa: F403
from config.settings.test import INSTALLED_APPS as BASE_INSTALLED_APPS
from config.settings.test import SPECTACULAR_SETTINGS as BASE_SPECTACULAR_SETTINGS

# Isolated B2/B3 test settings (avoids editing Developer A-owned config/settings/base.py)
INSTALLED_APPS = [*BASE_INSTALLED_APPS, "apps.appointments", "apps.opd"]
ROOT_URLCONF = "apps.appointments.test_urls"

SPECTACULAR_SETTINGS = {
    **BASE_SPECTACULAR_SETTINGS,
    "ENUM_NAME_OVERRIDES": {
        **BASE_SPECTACULAR_SETTINGS.get("ENUM_NAME_OVERRIDES", {}),
        "AppointmentStatusEnum": "apps.appointments.models.AppointmentStatus",
        "AppointmentVisitTypeEnum": "apps.appointments.models.VisitType",
        "AppointmentBookingSourceEnum": "apps.appointments.models.BookingSource",
        "EncounterStatusEnum": "apps.opd.models.EncounterStatus",
        "QueueTokenStatusEnum": "apps.appointments.models.QueueTokenStatus",
    },
}
