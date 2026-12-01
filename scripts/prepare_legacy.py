"""Prepare an isolated, unmodified legacy server for the optional comparison."""
import os,secrets,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];source=ROOT/'reference_code/assessment02_service';target=ROOT/'.build/legacy-service';private=ROOT/'.build/private';private.mkdir(parents=True,exist_ok=True)
shutil.copytree(source,target,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.sqlite3','.local_secret_key','media'))
os.environ['DJANGO_SECRET_KEY']='';os.environ['DJANGO_SETTINGS_MODULE']='photoblog.settings';os.environ['DJANGO_DEBUG']='1';os.environ['DJANGO_DB_PATH']=str(target/'db.sqlite3');os.environ['DJANGO_MEDIA_ROOT']=str(target/'media');os.environ['FCM_SERVICE_ACCOUNT_FILE']=''
subprocess.run([sys.executable,str(target/'manage.py'),'migrate','--noinput'],check=True)
sys.path.insert(0,str(target))
import django;django.setup()
from django.contrib.auth import get_user_model
password=private/'legacy-password'
if not password.exists():password.write_text(secrets.token_urlsafe(24));password.chmod(0o600)
u,created=get_user_model().objects.get_or_create(username='petlog5579')
if created:u.set_password(password.read_text().strip());u.save()
print('Isolated legacy server ready. Temporary password remains private. Run:')
print('.venv/bin/python .build/legacy-service/manage.py runserver 127.0.0.1:8001 --noreload')
