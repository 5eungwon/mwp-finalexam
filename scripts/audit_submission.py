"""Inspect the actual deliverable against objective template rules."""
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as E
from datetime import datetime
import hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[1];ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
report=ROOT/'FinalTerm 보고서.pptx';template=Path.home()/'Downloads/FinalTerm. 보고서(양식)_v2.0.pptx'
text=lambda data:[n.text for n in E.fromstring(data).findall('.//a:t',ns) if (n.text or '').strip()]
checks={}
with ZipFile(report) as z:
    slides=[n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')]
    checks['slides']=len(slides)
    if template.exists():
        with ZipFile(template) as old:checks['rules_page_unchanged']=text(z.read('ppt/slides/slide3.xml'))==text(old.read('ppt/slides/slide3.xml'))
    for i,col in [(8,5),(12,5)]:
        tbl=E.fromstring(z.read(f'ppt/slides/slide{i}.xml')).find('.//a:tbl',ns)
        checks[f'grader_cells_blank_slide_{i}']=all(not ''.join(tc.itertext()).strip() for tr in tbl.findall('a:tr',ns)[1:] for tc in [tr.findall('a:tc',ns)[col].find('a:txBody',ns)])
    videos=[n for n in z.namelist() if n.startswith('ppt/media/') and n.endswith('.mp4')]
    checks['mp4_embedded_exact']=len(videos)==1 and z.read(videos[0])==(ROOT/'deliverables/demo.mp4').read_bytes()
    video_slides=[n for n in slides if E.fromstring(z.read(n)).find('.//a:videoFile',ns) is not None]
    checks['internal_video_relationship']=len(video_slides)==1 and all(n.get('TargetMode')!='External' for f in video_slides for n in E.fromstring(z.read('ppt/slides/_rels/'+Path(f).name+'.rels')) if n.get('Type').endswith(('/video','/media')))
    checks['presentation_video_trigger']=len(video_slides)==1 and E.fromstring(z.read(video_slides[0])).find('p:timing',ns) is not None
    unused={'android-list-reviewed.png','service-local-list.png','service-local-detail.png'}
    hashes={hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'docs/evidence').glob('*.png') if p.name not in unused}
    media_hashes={hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('ppt/media/')}
    checks['raw_capture_bytes_preserved']=bool(hashes) and hashes<=media_hashes
    checks['no_duplicate_bullet_properties']=all(sum(c.tag.endswith('}buNone') for c in v)<=1 for n in slides for v in E.fromstring(z.read(n)).iter())
    checks['no_unfilled_placeholder']=all('??' not in '\n'.join(text(z.read(n))) for n in slides)
    secrets=[p.read_bytes().strip() for n in ['token','pythonanywhere-token','legacy-password'] if (p:=ROOT/'.build/private'/n).exists()]
    checks['no_credential_values_in_pptx']=not any(k and k in z.read(n) for n in z.namelist() for k in secrets)
video=json.loads((ROOT/'docs/verification/demo-video.json').read_text());checks['actual_demo_seconds']=float(video['probe']['format']['duration']);assert 60<=checks['actual_demo_seconds']<=180
checks['git_commits']=int(subprocess.check_output(['git','rev-list','--count','HEAD'],cwd=ROOT));assert checks['git_commits']>=6
checks['required_folders']=all((ROOT/n).is_dir() for n in ['Edge_System','Service_System','Client_System'])
checks['final_renderer']='Microsoft PowerPoint for Mac native save; prior 36-page LibreOffice visual review'
native=json.loads((ROOT/'docs/verification/powerpoint-native.json').read_text())
checks['powerpoint_final_video_playback_verified']=native['report_sha256']==hashlib.sha256(report.read_bytes()).hexdigest() and native['slideshow_space_trigger_played_actual_edge_frames']
result={'checked_at':datetime.now().astimezone().isoformat(),'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest(),'checks':checks,'user_checks':['ch08 comparison scope review and oral explanation','grading end date/service renewal','private access key handoff to grader','public GitHub publication scope','LMS upload']}
(ROOT/'docs/verification/report-structure.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
assert all(value for value in checks.values() if isinstance(value,bool))
