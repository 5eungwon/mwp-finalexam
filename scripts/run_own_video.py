"""Convenience launcher; reads the generated private application key silently."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--baseline',action='store_true');parser.add_argument('--server',default='http://127.0.0.1:8000');parser.add_argument('--preview',action='store_true');parser.add_argument('--config');args=parser.parse_args()
source=next(Path.home().joinpath('Downloads').glob('*반려*mp4'),None)
if source is None:
    import unicodedata
    source=next((p for p in (Path.home()/'Downloads').glob('*.mp4') if '반려' in unicodedata.normalize('NFC',p.name)),None)
if source is None and (ROOT/'deliverables/input.mp4').exists():source=ROOT/'deliverables/input.mp4'
if source is None:raise SystemExit('Own video not found in Downloads or deliverables/input.mp4.')
env=dict(os.environ,PETLOG_API_TOKEN=(ROOT/'.build/private/token').read_text().strip())
if args.baseline:command=[sys.executable,'-m','scripts.compare_video',str(source),'--publish-baseline','--server',args.server,'--output','docs/verification/baseline-published.json']
else:command=[sys.executable,'-m','Edge_System.run','--source',str(source),'--server',args.server]+(['--preview'] if args.preview else [])+(['--config',args.config] if args.config else [])
raise SystemExit(subprocess.run(command,cwd=ROOT,env=env).returncode)
