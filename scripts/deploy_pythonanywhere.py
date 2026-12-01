"""Two-stage PythonAnywhere deployment with old-site backup and rollback.

Reads the API credential only from its explicitly authorized private file.
The API credential never enters the source archive, remote commands, or logs.
"""
import argparse
import ast
import base64
import json
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
import requests

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/'.build/private'
USER='asdfgh0986'
DOMAIN=USER+'.pythonanywhere.com'
BASE='https://www.pythonanywhere.com/api/v0/user/'+USER

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','activate','rollback']);parser.add_argument('--console-id',type=int,default=48325526);args=parser.parse_args()
    session=requests.Session();session.headers['Authorization']='Token '+(PRIVATE/'pythonanywhere-token').read_text().strip()
    def api(method,path,**kw):
        response=session.request(method,BASE+path,timeout=(10,45),**kw)
        if not response.ok:raise RuntimeError(f'PythonAnywhere {method} {path}: HTTP {response.status_code}')
        return response
    def getfile(path,optional=False):
        r=session.get(BASE+'/files/path'+quote(path,safe='/'),timeout=(10,45))
        if optional and r.status_code==404:return None
        if r.status_code!=200:raise RuntimeError('Remote file read failed: '+str(r.status_code))
        return r.content
    def putfile(path,data):return api('POST','/files/path'+quote(path,safe='/'),files={'content':('content',data)})
    app='/webapps/'+DOMAIN+'/'
    statefile=PRIVATE/'deployment-state.json'
    if args.action=='prepare':
        previous=api('GET',app).json();mappings=api('GET',app+'static_files/').json()
        output=api('GET',f'/consoles/{args.console_id}/get_latest_output/').json().get('output','')
        plain=re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]','',output)
        if not re.search(r'[$#]\s*$',plain):raise RuntimeError('Existing Bash console is not idle. Nothing changed.')
        stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        root='/home/'+USER+'/petlog-final';release=root+'/releases/'+stamp;staging=root+'/staging/'+stamp;backup=root+'/backups/'+stamp
        wsgi='/var/www/'+USER+'_pythonanywhere_com_wsgi.py';old_wsgi=getfile(wsgi)
        oldpaths={'DJANGO_DB_PATH':previous['source_directory']+'/db.sqlite3','DJANGO_MEDIA_ROOT':previous['source_directory']+'/media'}
        for node in ast.walk(ast.parse(old_wsgi.decode())):
            if isinstance(node,ast.Assign) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str):
                for target in node.targets:
                    if isinstance(target,ast.Subscript) and isinstance(target.slice,ast.Constant) and target.slice.value in oldpaths:oldpaths[target.slice.value]=node.value.value
        state={'stamp':stamp,'root':root,'release':release,'staging':staging,'backup':backup,'wsgi':wsgi,'previous':previous,'mappings':mappings,'oldpaths':oldpaths,'console':args.console_id}
        statefile.write_text(json.dumps(state));statefile.chmod(0o600)
        (PRIVATE/'previous-wsgi.py').write_bytes(old_wsgi);(PRIVATE/'previous-wsgi.py').chmod(0o600)
        subprocess.run([sys.executable,str(ROOT/'scripts/package_service.py')],check=True,stdout=subprocess.DEVNULL)
        putfile(staging+'/source.zip',(ROOT/'.build/petlog-release.zip').read_bytes())
        putfile(root+'/seed-private.json',json.dumps({'application_token':(PRIVATE/'token').read_text().strip()}).encode())
        config=json.dumps(state)
        wrapper='''import json,os,pathlib,shutil,sqlite3,subprocess,traceback,zipfile
C=json.loads(%r)
result=pathlib.Path(C['staging'])/'result.json'
try:
    root=pathlib.Path(C['root']);backup=pathlib.Path(C['backup']);backup.mkdir(parents=True,exist_ok=False,mode=0o700)
    shutil.copy2(C['wsgi'],backup/'previous-wsgi.py')
    (backup/'previous-web-settings.json').write_text(json.dumps(C['previous']))
    (backup/'previous-static-mappings.json').write_text(json.dumps(C['mappings']))
    integrity='not-present'
    old_db=pathlib.Path(C['oldpaths']['DJANGO_DB_PATH'])
    if old_db.exists():
        with sqlite3.connect('file:'+str(old_db)+'?mode=ro',uri=True) as source:
            with sqlite3.connect(backup/'previous-database.sqlite3') as target:
                source.backup(target);integrity=target.execute('PRAGMA integrity_check').fetchone()[0]
        if integrity!='ok':raise RuntimeError('Backup integrity failed')
    source=pathlib.Path(C['previous']['source_directory'])
    shutil.copytree(source,backup/'previous-source',ignore=shutil.ignore_patterns('__pycache__','media','staticfiles','.venv','db.sqlite3'))
    release=pathlib.Path(C['release']);release.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(pathlib.Path(C['staging'])/'source.zip') as archive:archive.extractall(release)
    seed=root/'seed-private.json';seed.chmod(0o600)
    python=C['previous']['virtualenv_path']+'/bin/python'
    check="from importlib.metadata import version; from pip._vendor.packaging.requirements import Requirement; import pathlib,sys; requirements=[Requirement(s) for s in pathlib.Path(sys.argv[1]).read_text().splitlines() if s and not s.startswith('#')]; print({r.name:version(r.name) for r in requirements}); assert all(version(r.name) in r.specifier for r in requirements), 'Existing environment incompatible'"
    subprocess.run([python,'-c',check,str(release/'Service_System/requirements.txt')],check=True)
    subprocess.run([python,str(release/'deploy/prepare.py')],check=True)
    result.write_text(json.dumps({'status':'ready','backup_integrity':integrity,'release':str(release)}))
except Exception as error:
    result.write_text(json.dumps({'status':'failed','error_type':type(error).__name__}));traceback.print_exc()
''' % config
        putfile(staging+'/prepare-wrapper.py',wrapper.encode())
        command=shlex.quote(previous['virtualenv_path']+'/bin/python')+' '+shlex.quote(staging+'/prepare-wrapper.py')+' > '+shlex.quote(staging+'/prepare.log')+' 2>&1\n'
        api('POST',f'/consoles/{args.console_id}/send_input/',data={'input':command})
        print('Preparing isolated release:',release,flush=True)
        for attempt in range(60):
            data=getfile(staging+'/result.json',optional=True)
            if data:
                result=json.loads(data);print(json.dumps(result));
                if result['status']!='ready':raise RuntimeError('Preparation failed; previous site unchanged. Inspect private prepare.log.')
                state['ready']=result;statefile.write_text(json.dumps(state));return
            time.sleep(3)
        raise RuntimeError('Preparation still pending. Existing deployment unchanged.')
    state=json.loads(statefile.read_text())
    def rollback():
        putfile(state['wsgi'],(PRIVATE/'previous-wsgi.py').read_bytes())
        fields={k:state['previous'].get(k) or '' for k in ['source_directory','working_directory','virtualenv_path','force_https']}
        api('PATCH',app,data=fields)
        for m in state['mappings']:api('PATCH',app+f'static_files/{m["id"]}/',data={'url':m['url'],'path':m['path']})
        api('POST',app+'reload/');print('Previous deployment restored.')
    if args.action=='rollback':rollback();return
    if state.get('ready',{}).get('status')!='ready':raise RuntimeError('Prepare first')
    try:
        putfile(state['wsgi'],getfile(state['root']+'/petlog-wsgi.py'))
        project=state['release']+'/Service_System'
        api('PATCH',app,data={'source_directory':project,'working_directory':project,'virtualenv_path':state['previous']['virtualenv_path'],'force_https':True})
        static=next(m for m in state['mappings'] if m['url']=='/static/')
        api('PATCH',app+f'static_files/{static["id"]}/',data={'url':'/static/','path':project+'/staticfiles'})
        api('POST',app+'reload/')
        public=requests.Session();token=(PRIVATE/'token').read_text().strip();checks=[]
        for i in range(10):
            response=public.get('https://'+DOMAIN+'/api/me/',headers={'Authorization':'Token '+token},timeout=30)
            if response.status_code==200 and response.json().get('username')=='petlog5579':break
            time.sleep(3)
        else:raise RuntimeError('Authenticated cloud health check failed')
        checks.append({'name':'authenticated identity','status':200})
        anon=public.get('https://'+DOMAIN+'/api/events/',timeout=30)
        if anon.status_code!=401:raise RuntimeError('Anonymous access was not rejected')
        checks.append({'name':'anonymous rejected','status':anon.status_code})
        report={'status':'deployed','service_url':'https://'+DOMAIN,'deployed_at':datetime.now().astimezone().isoformat(),'source':project,'virtualenv':state['previous']['virtualenv_path'],'backup':state['backup'],'backup_integrity':state['ready']['backup_integrity'],'old_source_and_media_preserved':True,'checks':checks,'expiry':state['previous']['expiry']}
        (ROOT/'docs/verification/deployment.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
    except Exception:rollback();raise

if __name__=='__main__':main()
