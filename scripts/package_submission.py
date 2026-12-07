"""Package reviewable source and artifacts, excluding credentials/runtime data."""
import hashlib,json,os,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'deliverables';out.mkdir(exist_ok=True)
allowed=['Edge_System','Service_System','Client_System','reference_code','scripts','docs','deploy']
prune={'__pycache__','build','.gradle','.venv','.git','private_media','media','staticfiles','outbox','models','coverage'}
files=[]
for directory in allowed:
    for base,dirs,names in os.walk(ROOT/directory):
        dirs[:]=[d for d in dirs if d not in prune]
        for name in names:
            p=Path(base)/name
            if name in ['.DS_Store','local.properties','.local_secret_key'] or name.startswith('~$') or (name.startswith('.env') and name!='.env.example') or p.suffix in ['.pyc','.sqlite3','.jks','.keystore','.pt','.onnx']:continue
            files.append(p)
for name in ['README.md','url.txt','requirements.txt','.env.example','.gitignore','FinalTerm 보고서.pptx']:files.append(ROOT/name)
for name in ['demo.mp4','input.mp4','PetLog-debug.apk','source-history.bundle']:
    p=out/name
    if p.exists():files.append(p)
keys=[p.read_bytes().strip() for n in ['token','pythonanywhere-token','legacy-password'] if (p:=ROOT/'.build/private'/n).exists()]
def safe_data(p):
    data=p.read_bytes()
    if any(k and k in data for k in keys):raise RuntimeError('Credential value found in '+str(p.relative_to(ROOT)))
    if p.suffix in ['.pptx','.apk']:
        with zipfile.ZipFile(p) as z:
            if any(k and k in z.read(n) for n in z.namelist() if not n.endswith('/') for k in keys):raise RuntimeError('Credential in archive '+p.name)
    return data
archive=out/'펫로그_제출물.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(set(files)):
        safe_data(p);z.write(p,p.relative_to(ROOT))
manifest={'zip':archive.name,'files':len(set(files)),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'excluded':['credentials','database','private_media','model weights','build caches'],'items':[str(p.relative_to(ROOT)) for p in sorted(set(files))]}
(out/'제출파일목록.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));print('Submission ZIP:',manifest['files'],'files,',round(manifest['bytes']/1e6,2),'MB; credentials excluded')
