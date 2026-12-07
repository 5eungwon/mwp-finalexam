"""Add the user's actual execution evidence to the native-verified report.

Preserves raw screenshots and leaves the video slide, timing and media intact.
Run only after receiving the student's capture; it does not infer authorship
from the execution script's former hardcoded observation flag.
"""
import copy
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as E
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
for prefix,uri in NS.items():E.register_namespace(prefix,uri)
q=lambda prefix,name:'{'+NS[prefix]+'}'+name
inch=lambda v:str(round(v*914400))
TITLE=('학생 직접 실행: 2026-12-07 19:30 KST / 본인 촬영 197프레임\n'
       '기존02 실제 게시9건(ID10~18), 같은 검출의 새 시간 조건1건.\n'
       'ch08의 0→1 규칙 기반 기존02 코드, ONNX 어댑터·제목5579 사용.\n'
       '학생이 직접 실행·캡처 제공. 강의 원본 전체의 무수정 실행은 아님.')
NOTE='※ student_personal_observation:false는 스크립트 고정값(자동 판정 아님). 학생 제공 실행 캡처로 직접 실행 확인.'


def set_body(tx,text,size=None):
    template=copy.deepcopy(tx.find('a:p',NS))
    rpr=template.find('a:r/a:rPr',NS)
    if rpr is None:rpr=E.Element(q('a','rPr'),{'lang':'ko-KR'})
    for p in list(tx.findall('a:p',NS)):tx.remove(p)
    for line in text.split('\n'):
        p=E.SubElement(tx,q('a','p'))
        pp=template.find('a:pPr',NS)
        if pp is not None:p.append(copy.deepcopy(pp))
        if line:
            r=E.SubElement(p,q('a','r'));rp=copy.deepcopy(rpr)
            if size is not None:rp.set('sz',str(round(size*100)))
            r.append(rp);E.SubElement(r,q('a','t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=line


def update(path):
    observation=json.loads((ROOT/'docs/verification/student-observation.json').read_text())
    assert observation['student_personal_execution_confirmed']
    capture=ROOT/observation['screenshot']
    with zipfile.ZipFile(path) as z:parts={n:z.read(n) for n in z.namelist()}
    relationships=E.fromstring(parts['ppt/_rels/presentation.xml.rels'])
    targets={r.get('Id'):'ppt/'+r.get('Target').lstrip('/') for r in relationships if r.get('Type','').endswith('/slide')}
    ordered=E.fromstring(parts['ppt/presentation.xml']).find('p:sldIdLst',NS)
    paths={i+1:targets[s.get(q('r','id'))] for i,s in enumerate(ordered)}
    def slide(i):return E.fromstring(parts[paths[i]])
    def shape(x,sid):return next(s for s in x.findall('./p:cSld/p:spTree/p:sp',NS) if s.find('p:nvSpPr/p:cNvPr',NS).get('id')==str(sid))
    def save(i,x):parts[paths[i]]=E.tostring(x,encoding='utf-8',xml_declaration=True)
    x=slide(7);s=shape(x,4);set_body(s.find('p:txBody',NS),TITLE,14)
    xf=s.find('p:spPr/a:xfrm',NS);xf.find('a:ext',NS).set('cy',inch(1.3))
    pic=x.find('./p:cSld/p:spTree/p:pic',NS);pic.find('p:nvPicPr/p:cNvPr',NS).attrib.update(name='student-legacy-run.png',descr='학생 제공 실제 터미널 실행 화면, 원본 바이트 보존')
    pic.find('p:blipFill/a:blip',NS).set(q('r','embed'),'rIdStudentObservation')
    iw,ih=Image.open(capture).size;h=3.95;w=h*iw/ih;xf=pic.find('p:spPr/a:xfrm',NS);xf.find('a:off',NS).attrib.update(x=inch(.63+(9.5-w)/2),y=inch(2.65));xf.find('a:ext',NS).attrib.update(cx=inch(w),cy=inch(h))
    tree=x.find('./p:cSld/p:spTree',NS)
    for old in list(tree.findall('p:sp',NS)):
        if old.find('p:nvSpPr/p:cNvPr',NS).get('name')=='Student observation flag note':tree.remove(old)
    foot=copy.deepcopy(s);nv=foot.find('p:nvSpPr/p:cNvPr',NS);nv.attrib.update(id=str(max(int(n.get('id')) for n in tree.findall('.//p:cNvPr',NS))+1),name='Student observation flag note');set_body(foot.find('p:txBody',NS),NOTE,8.5)
    xf=foot.find('p:spPr/a:xfrm',NS);xf.find('a:off',NS).attrib.update(x=inch(.63),y=inch(6.68));xf.find('a:ext',NS).attrib.update(cx=inch(9.5),cy=inch(.27));tree.append(foot);save(7,x)
    relpath='ppt/slides/_rels/slide7.xml.rels';rel=E.fromstring(parts[relpath]);uri='http://schemas.openxmlformats.org/package/2006/relationships'
    if not any(r.get('Id')=='rIdStudentObservation' for r in rel):E.SubElement(rel,'{'+uri+'}Relationship',{'Id':'rIdStudentObservation','Type':NS['r']+'/image','Target':'../media/student-legacy-run.png'})
    parts[relpath]=E.tostring(rel,encoding='utf-8',xml_declaration=True).replace(b'xmlns:ns0=',b'xmlns=').replace(b'<ns0:',b'<').replace(b'</ns0:',b'</')
    parts['ppt/media/student-legacy-run.png']=capture.read_bytes()
    x=slide(13);tx=x.find('.//a:tbl',NS).findall('a:tr',NS)[1].findall('a:tc',NS)[1].find('a:txBody',NS);set_body(tx,'본인 촬영197프레임(6.57초)에서 기존0→1 자동등록9건. 학생이12/7 직접 재실행하여 확인. 짧은 미검출마다 재진입으로 처리해 반복 기록한다.',11);save(13,x)
    x=slide(23);set_body(shape(x,4).find('p:txBody',NS),'학생: 12/7 직접 비교 실행·캡처 제공. AI 수행 범위와 구분.\n학생의 코드 검토·수정·구두 설명 준비 여부는 아직 미확인.',14)
    rows=x.find('.//a:tbl',NS).findall('a:tr',NS)
    for row,col,text in [(1,2,'학생: 기존9건 / 새 조건1건 재현\nCodex: Django22 / Edge16·Android 계측'),(1,3,'학생: 12/7 직접 실행·캡처\n학생 직접 코드 수정은 미확인'),(3,3,'학생 제공 직접 실행 캡처 반영\n기존02 기반 비교 범위를 명시')]:set_body(rows[row].findall('a:tc',NS)[col].find('a:txBody',NS),text,11)
    save(23,x)
    x=slide(25)
    for n in x.findall('.//a:t',NS):
        if n.text:n.text=n.text.replace('실제 웹캠·장시간 운영·학생 직접 관찰과 구두 확인 준비는 별도 필요.','실제 웹캠·장시간 운영·구두 확인 준비는 별도 필요. 비교는 ch08 기반 기존02 코드 범위.')
    save(25,x)
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)


if __name__=='__main__':update(ROOT/'FinalTerm 보고서.pptx')
