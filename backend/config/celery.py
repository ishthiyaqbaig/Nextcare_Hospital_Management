import os
from pathlib import Path

from celery import Celery
from dotenv import load_dotenv

root_dir = Path(__file__).resolve().parent.parent.parent
env_file = root_dir / ".env"
if env_file.exists():
    load_dotenv(env_file)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("nextcare")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
