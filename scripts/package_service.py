"""Source-only deployment zip. No DB/media/secrets."""
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
output=ROOT/'.build/petlog-release.zip'
output.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
    for folder in ['Service_System','deploy']:
        for path in sorted((ROOT/folder).rglob('*')):
            if not path.is_file() or any(part in {'__pycache__','private_media','staticfiles','.venv'} for part in path.parts):continue
            if path.suffix in {'.sqlite3','.pyc'} or path.name.startswith('.'):continue
            archive.write(path,path.relative_to(ROOT))
print(output)
