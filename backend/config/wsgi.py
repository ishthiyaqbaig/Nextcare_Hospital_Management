import os
from pathlib import Path

from django.core.wsgi import get_wsgi_application

from config.env import load_nextcare_env

root_dir = Path(__file__).resolve().parent.parent.parent
load_nextcare_env(root_dir)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

application = get_wsgi_application()
