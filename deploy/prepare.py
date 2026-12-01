"""Prepare an isolated PythonAnywhere release. Does not switch current WSGI."""
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

home = Path.home()
root = home / 'petlog-final'
source = Path(__file__).resolve().parents[1] / 'Service_System'
data = root / 'data'
data.mkdir(parents=True, exist_ok=True, mode=0o700)
config_path = root / 'settings-private.json'
if not config_path.exists():
    config = {'DJANGO_SECRET_KEY': secrets.token_urlsafe(48), 'DJANGO_DEBUG': '0',
              'DJANGO_ALLOWED_HOSTS': home.name + '.pythonanywhere.com',
              'DJANGO_CSRF_TRUSTED_ORIGINS': 'https://' + home.name + '.pythonanywhere.com',
              'DJANGO_SECURE_SSL_REDIRECT': '1', 'PETLOG_DB_PATH': str(data / 'db.sqlite3'),
              'PETLOG_MEDIA_ROOT': str(data / 'private_media')}
    config_path.write_text(json.dumps(config));config_path.chmod(0o600)
config = json.loads(config_path.read_text());os.environ.update(config)
subprocess.run([sys.executable,str(source/'manage.py'),'migrate','--noinput'],check=True)
subprocess.run([sys.executable,str(source/'manage.py'),'collectstatic','--noinput'],check=True)
subprocess.run([sys.executable,str(source/'manage.py'),'check','--deploy'],check=True)
sys.path.insert(0,str(source));os.environ['DJANGO_SETTINGS_MODULE']='petlog.settings'
import django
django.setup()
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
seed_path = root / 'seed-private.json'
seed = json.loads(seed_path.read_text())
user, created = get_user_model().objects.get_or_create(username='petlog5579')
if created:
    user.set_unusable_password();user.save()
token, _ = Token.objects.get_or_create(user=user, defaults={'key':seed['application_token']})
if token.key != seed['application_token']:
    raise RuntimeError('Existing app token differs. Nothing was rotated.')
seed_path.unlink()
wsgi = f'''import os, sys, json
from pathlib import Path
os.environ.update(json.loads(Path({str(config_path)!r}).read_text()))
sys.path.insert(0, {str(source)!r})
os.environ['DJANGO_SETTINGS_MODULE'] = 'petlog.settings'
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
'''
(root/'petlog-wsgi.py').write_text(wsgi)
print('PREPARED',source)
print('STATIC',source/'staticfiles')
print('WSGI',root/'petlog-wsgi.py')
print('Private DB and photos isolated. Existing deployment unchanged.')
