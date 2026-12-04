import os
from pathlib import Path

from celery import Celery

from config.env import load_nextcare_env

root_dir = Path(__file__).resolve().parent.parent.parent
load_nextcare_env(root_dir)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("nextcare")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
