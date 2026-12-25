"""
WSGI config for foodway project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/
"""

import os
import shutil
from pathlib import Path

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'foodway.settings')

application = get_wsgi_application()

# On Vercel's read-only serverless filesystem, initialize the writable /tmp SQLite DB
# once per cold start so the app loads immediately with seeded demo data.
if os.environ.get('VERCEL') and os.environ.get('DB_ENGINE', 'sqlite').lower() == 'sqlite':
    from django.conf import settings
    from django.core.management import call_command

    db_path = Path(settings.DATABASES['default']['NAME'])
    ready_marker = db_path.with_suffix('.ready')
    if not ready_marker.exists() or not db_path.exists() or db_path.stat().st_size == 0:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        source_db = settings.BASE_DIR / 'db.sqlite3'
        if source_db.exists():
            shutil.copy2(source_db, db_path)
        else:
            call_command('migrate', interactive=False, verbosity=0)
            call_command('seed_mealmet', verbosity=0)
        ready_marker.touch()
