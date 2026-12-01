"""Run real Android instrumentation without putting tokens in argv/logs."""
import json
import os
import subprocess
import shlex
from pathlib import Path
import argparse

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--server',default='http://10.0.2.2:8000');parser.add_argument('--demo',action='store_true');parser.add_argument('--skip-install',action='store_true');args=parser.parse_args()
adb=str(Path(os.getenv('ANDROID_HOME',str(Path.home()/'Library/Android/sdk')))/'platform-tools/adb')
token=(ROOT/'.build/private/token').read_text().strip()
def run(*items,**kw):return subprocess.run([adb,*items],check=True,**kw)
if not args.skip_install:
    run('install','-r',str(ROOT/'Client_System/app/build/outputs/apk/debug/app-debug.apk'))
    run('install','-r',str(ROOT/'Client_System/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk'))
run('shell','run-as','kr.ac.petlog','mkdir','-p','files')
payload=json.dumps({'server':args.server,'token':token,'demo':args.demo}).encode()
run('shell','run-as kr.ac.petlog sh -c '+shlex.quote('cat > files/integration-private.json'),input=payload)
try:
    result=subprocess.run([adb,'shell','am','instrument','-w','kr.ac.petlog.test/android.test.InstrumentationTestRunner'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
finally:
    run('shell','run-as','kr.ac.petlog','rm','-f','files/integration-private.json')
text=result.stdout.decode();print(text)
if 'OK (1 test)' not in text:raise SystemExit('Android integration failed')
out=ROOT/'docs/evidence';out.mkdir(exist_ok=True)
for name in ['android-list.png','android-detail.png','android-reviewed.png','android-list-reviewed.png','android-filter-dog.png','android-filter-empty.png','android-auth-error.png']:
    screenshot=run('exec-out','run-as','kr.ac.petlog','cat','files/'+name,stdout=subprocess.PIPE).stdout
    (out/name).write_bytes(screenshot)
(ROOT/'docs/verification/android-integration.txt').write_text(text.rstrip()+'\n')
