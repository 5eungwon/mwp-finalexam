"""Inspect the actual deliverable against objective template rules."""
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as E
from datetime import datetime
import hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[1];ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
report=ROOT/'FinalTerm 보고서.pptx';template=Path.home()/'Downloads/FinalTerm. 보고서(양식)_v2.0.pptx'
text=lambda data:[n.text or '' for n in E.fromstring(data).findall('.//a:t',ns)]
checks={}
with ZipFile(report) as z:
    slides=[n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')]
    checks['slides']=len(slides)
    if template.exists():
        with ZipFile(template) as old:checks['rules_page_unchanged']=text(z.read('ppt/slides/slide3.xml'))==text(old.read('ppt/slides/slide3.xml'))
    for i,col in [(8,5),(12,5)]:
        tbl=E.fromstring(z.read(f'ppt/slides/slide{i}.xml')).find('.//a:tbl',ns)
        checks[f'grader_cells_blank_slide_{i}']=all(not ''.join(tc.itertext()).strip() for tr in tbl.findall('a:tr',ns)[1:] for tc in [tr.findall('a:tc',ns)[col].find('a:txBody',ns)])
    checks['mp4_embedded_exact']=z.read('ppt/media/petlog-demo.mp4')==(ROOT/'deliverables/demo.mp4').read_bytes()
    checks['internal_video_relationship']=all(n.get('TargetMode')!='External' for n in E.fromstring(z.read('ppt/slides/_rels/slide20.xml.rels')) if n.get('Type').endswith(('/video','/media')))
    hashes={hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'docs/evidence').glob('*.png')}
    checks['raw_capture_bytes_preserved']=all(hashlib.sha256(z.read(n)).hexdigest() in hashes for n in z.namelist() if n.startswith('ppt/media/petlog-') and n.endswith('.png'))
    checks['no_duplicate_bullet_properties']=all(sum(c.tag.endswith('}buNone') for c in v)<=1 for n in slides for v in E.fromstring(z.read(n)).iter())
    checks['no_unfilled_placeholder']=all('??' not in '\n'.join(text(z.read(n))) for n in slides)
    secrets=[p.read_bytes().strip() for n in ['token','pythonanywhere-token','legacy-password'] if (p:=ROOT/'.build/private'/n).exists()]
    checks['no_credential_values_in_pptx']=not any(k and k in z.read(n) for n in z.namelist() for k in secrets)
video=json.loads((ROOT/'docs/verification/demo-video.json').read_text());checks['actual_demo_seconds']=float(video['probe']['format']['duration']);assert 60<=checks['actual_demo_seconds']<=180
checks['git_commits']=int(subprocess.check_output(['git','rev-list','--count','HEAD'],cwd=ROOT));assert checks['git_commits']>=6
checks['required_folders']=all((ROOT/n).is_dir() for n in ['Edge_System','Service_System','Client_System'])
checks['final_renderer']='LibreOffice 26.8.3 with installed Microsoft Malgun Gothic'
checks['powerpoint_final_video_playback_verified']=False
result={'checked_at':datetime.now().astimezone().isoformat(),'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest(),'checks':checks,'user_checks':['student direct observation and oral explanation','PowerPoint embedded video playback click','grading end date/service renewal','private access key handoff to grader','public GitHub publication scope']}
(ROOT/'docs/verification/report-structure.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
assert all(value for key,value in checks.items() if isinstance(value,bool) and key!='powerpoint_final_video_playback_verified')
