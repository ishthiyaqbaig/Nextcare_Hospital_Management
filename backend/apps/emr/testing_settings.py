from config.settings.test import *  # noqa: F403
from config.settings.test import INSTALLED_APPS as BASE_INSTALLED_APPS
from config.settings.test import SPECTACULAR_SETTINGS as BASE_SPECTACULAR_SETTINGS

# Isolated B5 EMR test settings (avoids editing Developer A-owned config/settings/base.py)
INSTALLED_APPS = [*BASE_INSTALLED_APPS, "apps.emr"]
ROOT_URLCONF = "apps.emr.testing_urls"

SPECTACULAR_SETTINGS = {
    **BASE_SPECTACULAR_SETTINGS,
    "ENUM_NAME_OVERRIDES": {
        **BASE_SPECTACULAR_SETTINGS.get("ENUM_NAME_OVERRIDES", {}),
        "EmrAllergyStatusEnum": "apps.emr.models.AllergyStatus",
        "EmrDiagnosisTypeEnum": "apps.emr.models.DiagnosisType",
        "EmrDiagnosisStatusEnum": "apps.emr.models.DiagnosisStatus",
        "EmrNoteTypeEnum": "apps.emr.models.NoteType",
        "EmrNoteStatusEnum": "apps.emr.models.NoteStatus",
        "EmrNoteVersionApprovalStatusEnum": "apps.emr.models.NoteVersionApprovalStatus",
    },
}
