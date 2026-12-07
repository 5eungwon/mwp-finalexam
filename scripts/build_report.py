"""Fill the supplied PPTX in place at the OOXML level.

The presentation/Artifact runtime is unavailable in this local session. This
fallback retains original masters, logos, editable tables and the rules page.
PowerPoint renders the result for visual QA. No python-pptx is used.
"""
import copy
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as E
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=Path('/Users/gimseung-won/Downloads/FinalTerm. 보고서(양식)_v2.0.pptx')
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
for prefix,uri in NS.items():E.register_namespace(prefix,uri)
REL='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
q=lambda p,n:f'{{{NS[p]}}}{n}'
inch=lambda n:str(round(n*914400))
with zipfile.ZipFile(TEMPLATE) as src:parts={n:src.read(n) for n in src.namelist()}
slides={i:E.fromstring(parts[f'ppt/slides/slide{i}.xml']) for i in range(1,23)}
measurement=json.loads((ROOT/'docs/verification/video-measurement.json').read_text())
deployment=json.loads((ROOT/'docs/verification/deployment.json').read_text()) if (ROOT/'docs/verification/deployment.json').exists() else {}
cloud=deployment.get('status')=='deployed'
server='https://asdfgh0986.pythonanywhere.com'


def shape(slide,id):
    for s in slide.findall('./p:cSld/p:spTree/p:sp',NS):
        if s.find('p:nvSpPr/p:cNvPr',NS).get('id')==str(id):return s
    raise KeyError(id)


def body_text(tx,text,size=None,color='263B55',bold=False):
    old=tx.find('a:p',NS)
    old_props=copy.deepcopy(old.find('a:pPr',NS)) if old is not None and old.find('a:pPr',NS) is not None else E.Element(q('a','pPr'))
    old_props.set('marL','0');old_props.set('indent','0')
    for child in list(old_props):
        if child.tag in [q('a','buChar'),q('a','buAutoNum'),q('a','buNone'),q('a','tabLst')]:old_props.remove(child)
    E.SubElement(old_props,q('a','buNone'))
    for p in list(tx.findall('a:p',NS)):tx.remove(p)
    for line in text.split('\n'):
        p=E.SubElement(tx,q('a','p'));p.append(copy.deepcopy(old_props))
        run=E.SubElement(p,q('a','r'));rp=E.SubElement(run,q('a','rPr'),{'lang':'ko-KR','sz':str(round((size or 14)*100)),'b':'1' if bold else '0'})
        sf=E.SubElement(rp,q('a','solidFill'));E.SubElement(sf,q('a','srgbClr'),{'val':color})
        E.SubElement(rp,q('a','latin'),{'typeface':'맑은 고딕'});E.SubElement(rp,q('a','ea'),{'typeface':'맑은 고딕'})
        E.SubElement(run,q('a','t')).text=line
        end=copy.deepcopy(rp);end.tag=q('a','endParaRPr');p.append(end)


def settext(i,id,text,size=14,color='263B55',pos=None):
    s=shape(slides[i],id);tx=s.find('p:txBody',NS);body_text(tx,text,size,color)
    bp=tx.find('a:bodyPr',NS)
    if bp is not None:
        bp.set('wrap','square')
        for child in list(bp):
            if child.tag in {q('a','spAutoFit'),q('a','normAutofit')}:bp.remove(child)
        E.SubElement(bp,q('a','noAutofit'))
    if pos:
        xfrm=s.find('p:spPr/a:xfrm',NS)
        xfrm.find('a:off',NS).attrib.update(x=inch(pos[0]),y=inch(pos[1]));xfrm.find('a:ext',NS).attrib.update(cx=inch(pos[2]),cy=inch(pos[3]))


def cell(i,row,col,text,size=10):
    tbl=slides[i].find('.//a:tbl',NS)
    tc=tbl.findall('a:tr',NS)[row].findall('a:tc',NS)[col]
    body_text(tc.find('a:txBody',NS),text,size,'FFFFFF' if row==0 else '263B55',row==0)


def addtext(i,text,x,y,w,h,size=13,color='263B55',fill=None,outline=None):
    tree=slides[i].find('./p:cSld/p:spTree',NS)
    id=max(int(n.get('id')) for n in tree.findall('.//p:cNvPr',NS))+1
    sp=E.SubElement(tree,q('p','sp'));nv=E.SubElement(sp,q('p','nvSpPr'))
    E.SubElement(nv,q('p','cNvPr'),{'id':str(id),'name':f'PetLog {id}'})
    E.SubElement(nv,q('p','cNvSpPr'),{'txBox':'1'});E.SubElement(nv,q('p','nvPr'))
    pr=E.SubElement(sp,q('p','spPr'));xf=E.SubElement(pr,q('a','xfrm'));E.SubElement(xf,q('a','off'),{'x':inch(x),'y':inch(y)});E.SubElement(xf,q('a','ext'),{'cx':inch(w),'cy':inch(h)})
    geom=E.SubElement(pr,q('a','prstGeom'),{'prst':'rect'});E.SubElement(geom,q('a','avLst'))
    if fill:E.SubElement(E.SubElement(pr,q('a','solidFill')),q('a','srgbClr'),{'val':fill})
    else:E.SubElement(pr,q('a','noFill'))
    line=E.SubElement(pr,q('a','ln'))
    if outline:E.SubElement(E.SubElement(line,q('a','solidFill')),q('a','srgbClr'),{'val':outline})
    else:E.SubElement(line,q('a','noFill'))
    tx=E.SubElement(sp,q('p','txBody'));E.SubElement(tx,q('a','bodyPr'),{'wrap':'square','lIns':'50000','rIns':'50000','tIns':'50000','bIns':'50000'});E.SubElement(tx,q('a','lstStyle'));body_text(tx,text,size,color)
    return sp


def addimage(i,path,x,y,w,h,crop=None):
    path=ROOT/path
    if not path.exists():return False
    data=path.read_bytes();im=Image.open(path)
    iw,ih=im.width,im.height
    if crop:iw*=1-crop[0]-crop[2];ih*=1-crop[1]-crop[3]
    ratio=min(w/iw,h/ih);ww,hh=iw*ratio,ih*ratio
    x+=(w-ww)/2;y+=(h-hh)/2
    name=f'petlog-{i}-{path.stem}.png';parts['ppt/media/'+name]=data
    relpath=f'ppt/slides/_rels/slide{i}.xml.rels'
    rels=E.fromstring(parts[relpath]) if relpath in parts else E.Element('{'+REL+'}Relationships')
    ids={r.get('Id') for r in rels};rid='rIdPetLog'+str(len(ids)+1)
    E.SubElement(rels,'{'+REL+'}Relationship',{'Id':rid,'Type':NS['r']+'/image','Target':'../media/'+name});parts[relpath]=E.tostring(rels,encoding='utf-8',xml_declaration=True)
    tree=slides[i].find('./p:cSld/p:spTree',NS);id=max(int(n.get('id')) for n in tree.findall('.//p:cNvPr',NS))+1
    pic=E.SubElement(tree,q('p','pic'));nv=E.SubElement(pic,q('p','nvPicPr'));E.SubElement(nv,q('p','cNvPr'),{'id':str(id),'name':path.name,'descr':'실행 중인 화면 직접 캡처. 원본 픽셀과 이미지 바이트 보존.'});E.SubElement(nv,q('p','cNvPicPr'));E.SubElement(nv,q('p','nvPr'))
    bf=E.SubElement(pic,q('p','blipFill'));E.SubElement(bf,q('a','blip'),{q('r','embed'):rid})
    if crop:E.SubElement(bf,q('a','srcRect'),dict(zip(['l','t','r','b'],[str(round(v*100000)) for v in crop])))
    E.SubElement(E.SubElement(bf,q('a','stretch')),q('a','fillRect'))
    pr=E.SubElement(pic,q('p','spPr'));xf=E.SubElement(pr,q('a','xfrm'));E.SubElement(xf,q('a','off'),{'x':inch(x),'y':inch(y)});E.SubElement(xf,q('a','ext'),{'cx':inch(ww),'cy':inch(hh)});E.SubElement(E.SubElement(pr,q('a','prstGeom'),{'prst':'rect'}),q('a','avLst'))
    return True


def clear_content(i,keep=(2,3)):
    tree=slides[i].find('./p:cSld/p:spTree',NS)
    for s in list(tree):
        if s.tag in {q('p','nvGrpSpPr'),q('p','grpSpPr')}:continue
        nv=s.find('p:nvSpPr/p:cNvPr',NS)
        if nv is not None and int(nv.get('id')) in keep:continue
        tree.remove(s)


def source_note(i,text):
    relpath=f'ppt/slides/_rels/slide{i}.xml.rels';rels=E.fromstring(parts[relpath])
    old=next((r for r in rels if r.get('Type','').endswith('/notesSlide')),None)
    if old is not None:
        # Every duplicated source keeps its own notes relationship below.
        target=old.get('Target').split('/')[-1];name='ppt/notesSlides/'+target
        if name in parts:
            root=E.fromstring(parts[name]);sp=root.find('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]',NS) if False else None
            for candidate in root.findall('.//p:sp',NS):
                ph=candidate.find('p:nvSpPr/p:nvPr/p:ph',NS)
                if ph is not None and ph.get('type')=='body':body_text(candidate.find('p:txBody',NS),text,11);parts[name]=E.tostring(root,encoding='utf-8',xml_declaration=True);return


# Cover and original rule/requirement pages stay in their requested positions.
settext(1,3,'FinalTerm 보고서\n제목: 펫로그',28,'FFFFFF',(.98,2.25,8.7,1.25))
settext(1,4,'학번: 2021105579\n이름: 김승원',18,'FFFFFF',(6.8,4.15,3.25,.9))
settext(2,2,'2',12) if False else None
settext(6,4,'외출 중인 보호자가 관심 구역의 강아지·고양이 사진을 확인한다.\n\n감지 순간을 자동 기록하고 날짜·동물 종류로 필요한 장면을 찾는다.\n확인 상태는 서버에 저장해 앱을 다시 열어도 유지한다.\n\n범위: 영상 1개, 관심 구역 1개, 클래스 점유 상태\n개체 식별·행동 분석·건강 판단·푸시 알림은 포함하지 않는다.',18,pos=(.63,1.5,9.2,4.7))
settext(7,4,f'제공 영상 로컬 측정: 197프레임 / 30fps / 6.57초\n동일 모델·신뢰도 0.5에서 기존 0→1 규칙 9회, 새 시간 조건 1회\n강아지 검출 35프레임. 짧은 미검출로 기존 규칙의 재진입이 반복됨.\n\n비교 범위: 기존 과제02의 전환 규칙을 같은 YOLO 출력에 적용\n학생 직접 ch08 실행·관찰 화면은 별도 확인 필요',14,pos=(.63,1.22,9.4,2.0))
addimage(7,'docs/evidence/service-local-list.png',.63,3.3,9.5,3.1)

# Redraw the requested architecture as editable native objects.
clear_content(5);settext(5,3,'시스템 구성도',20)
addtext(5,'입력: 직접 촬영 영상 또는 웹캠',.65,1.25,8.9,.45,16)
for x,title,body in [(.65,'EDGE SYSTEM','Python / OpenCV DNN\nYOLOv5n COCO 80클래스\nROI + 연속 3프레임\n3초 미감지 후 재등록\n로컬 outbox'),(4.1,'SERVICE SYSTEM','Django / PythonAnywhere\n토큰·소유권 검사\n이벤트 + 비공개 사진\nowner + UUID 유일성\n목록·이미지·상태 API'),(7.55,'ANDROID CLIENT','Java Native App\n인증 사진 목록·상세\n날짜·종류·상태 필터\n확인 완료 저장\n오류 안내·재시도')]:
    addtext(5,title,x,2.0,2.65,.4,15,'FFFFFF','4676A4')
    addtext(5,body,x,2.45,2.65,2.65,14,'263B55','EEF2F7','B8C9D9')
addtext(5,'→',3.34,3.1,.65,.5,24,'BC4D45');addtext(5,'→',6.79,3.1,.65,.5,24,'BC4D45')
addtext(5,'사진·정보 POST\nHTTPS / TCP 443',2.95,1.65,1.8,.7,11,'BC4D45')
addtext(5,'一覧 GET / 사진 GET\n상태 PATCH\nHTTPS / TCP 443'.replace('一覧','목록'),6.42,1.5,1.8,.9,11,'BC4D45')
addtext(5,'응답: 생성 ID / JSON 목록 / JPEG·PNG 사진\n로컬 검증: Edge → 127.0.0.1:8000, Android → 10.0.2.2:8000 (HTTP)\n빨간 글씨: 기본 구성에서 바뀐 인증 REST 경로·포트. 외부 공개 /media/ 없음',.65,5.5,9.5,.85,12,'BC4D45')

locations={1:('Edge_System/yolo.py\nYoloV5.__init__()','O','X'),2:('Edge_System/coco.py, NAMES\nyolo.py, detect()','O','X'),3:('Edge_System/detection.py\nOccupancyDetector.update()','O','X'),4:('Edge_System/outbox.py\nOutbox.flush()','O','X'),5:('F1, F2','O','X'),6:('events/views.py, LoginToken\nweb_login()','O','X'),7:('Service_System/events/views.py\ngallery(), event_detail()','O','X'),8:('Service_System/events/views.py\nEventViewSet.create()','O','X'),9:('Service_System/events/views.py\nlist(), image()','O','X'),10:('F2, F3','O','X'),11:('Client_System/.../MainActivity.java\nlistScreen(), renderRows()','O','X'),12:('Client_System/.../Api.java\nrequest(), MainActivity.loadImage()','O','X'),13:('Client_System/.../MainActivity.java\ndetailScreen(), load()','O','X'),14:('F3','O','X')}
for row,(loc,done,repl) in locations.items():
    cell(8,row,2,done,10);cell(8,row,3,repl,10);cell(8,row,4,loc,8.5);cell(8,row,5,'',10)
for row,text in {1:'1. Edge System\nPython',6:'2. Service System\nDjango\nPythonAnywhere',11:'3. Client System\nAndroid Native'}.items():cell(8,row,0,text,9)
for row,text in enumerate(['1-1. YOLOv5 사전학습 모델','1-2. COCO 80클래스 추론','1-3. 같은 클래스의 점유 변화 감지','1-4. 사진 게시 HTTP REST API 사용','1-5. 자유 기능 F1, F2','2-1. 보안키 인증','2-2. Image Blog 및 관리','2-3. 사진 게시 HTTP REST API 제공','2-4. 목록·이미지 획득 REST API 제공','2-5. 자유 기능 F2, F3','3.1. 사진 목록 화면','3.2. 목록·이미지 획득 REST API 사용','3.3. 사용자 시나리오 및 UI','3-4. 자유 기능 F3'],1):cell(8,row,1,text,9)
for row,text in {2:'Edge_System/coco.py, NAMES\nEdge_System/yolo.py, detect()',6:'Service_System/events/views.py\nLoginToken / web_login()',11:'Client_System/app/src/main/\njava/kr/ac/petlog/MainActivity.java\nlistScreen() / renderRows()',12:'Client_System/app/src/main/\njava/kr/ac/petlog/Api.java, request()\nMainActivity.java, loadImage()',13:'Client_System/app/src/main/\njava/kr/ac/petlog/MainActivity.java\ndetailScreen() / load()'}.items():cell(8,row,4,text,8)
tbl8=slides[8].find('.//a:tbl',NS)
for row,tr in enumerate(tbl8.findall('a:tr',NS)):tr.set('h',inch(.38 if row==0 else (.42 if row>=11 else .33)))
slides[8].find('.//p:graphicFrame/p:xfrm/a:ext',NS).set('cy',inch(5.36))
settext(8,6,'판정 칸은 공란. 구현 위치는 저장소 기준 경로. PythonAnywhere: '+('배포 확인' if cloud else '배포 검증 전'),10,pos=(.5,6.78,9.8,.28))

# Common implementation evidence pages.
for id,text in {3:'1-1. YOLOv5n 사전학습 ONNX\nEdge_System/yolo.py, YoloV5\n공식 v7.0 모델 SHA-256 검증',4:'1-2. COCO 80클래스 추론\nEdge_System/coco.py, NAMES\ncat/dog는 추론 후 기록 대상만 선택',5:'1-3. 클래스 점유 변화\nEdge_System/detection.py, update()\n동일 영상 9회에서 1회로 감소',6:'1-4. multipart REST 게시\nEdge_System/outbox.py, flush()\n실제 영상 → 이벤트 ID 1 / HTTP 201'}.items():
    settext(9,id,text,12,pos=((.55 if id in (3,5) else 5.57),(1.25 if id in (3,4) else 4.2),4.55,1.0))
addtext(9,'Edge 터미널 실행 캡처는 미확보\n실제 추론·전송은 기계 검증 기록으로 확인\n로그 파일 화면을 캡처 증빙으로 대신하지 않음',.6,2.5,4.5,1.25,12,'A1453D')
addimage(9,'docs/evidence/service-local-detail.png',5.6,2.4,4.5,1.55)
addtext(9,'원본 영상 197프레임, 459개 전체 검출\n기록 이벤트 1건, 대기 0건\n측정 기록: docs/verification/video-measurement.json',.6,5.4,9.5,.75,12)
for id,text in {3:'2-1. 토큰 로그인·소유권\nevents/views.py, LoginToken / web_login\n익명 401, 타인 접근 404 테스트',4:'2-2. 사진 Blog·확인·삭제\nevents/views.py, gallery / web_delete\n비공개 파일 삭제 정리',5:'2-3. 사진 게시 REST API\nevents/views.py, EventViewSet.create\n같은 UUID 재전송 200, 충돌 409',6:'2-4. 목록·인증 이미지 API\nevents/views.py, get_queryset / image\nimage/* 요청에서 JPEG·PNG 응답'}.items():
    settext(10,id,text,12,pos=((.55 if id in (3,5) else 5.57),(1.25 if id in (3,4) else 4.25),4.55,1.0))
addimage(10,'docs/evidence/service-cloud-list.png' if cloud else 'docs/evidence/service-local-list.png',.6,2.4,4.5,1.55)
addimage(10,'docs/evidence/service-cloud-detail.png' if cloud else 'docs/evidence/service-local-detail.png',5.6,5.35,4.5,1.25)
for id,text in {3:'3.1. 인증 사진 목록\nMainActivity.java, listScreen / renderRows',4:'3.2. 목록·원본 API 사용\nApi.java, request\nMainActivity.java, loadImage',5:'3.3. 필터·상세·확인 UI\nMainActivity.java, load / detailScreen'}.items():
    settext(11,id,text,12,pos=((.55 if id in (3,5) else 5.57),(1.25 if id in (3,4) else 4.25),4.55,.9))
tree11=slides[11].find('./p:cSld/p:spTree',NS)
for candidate in list(tree11):
    nv=candidate.find('p:nvSpPr/p:cNvPr',NS)
    if nv is not None and nv.get('id')=='6':tree11.remove(candidate)
addimage(11,'docs/evidence/android-list.png',.7,2.2,4.0,3.95)
addimage(11,'docs/evidence/android-reviewed.png',5.6,2.3,4.4,3.9)

for row,values in enumerate([['F1','시간 조건으로 반복 감지 억제','짧은 가림 때 반복 기록','Edge','detection.py',''],['F2','응답 유실 시 중복 저장 방지','같은 이벤트의 중복 게시','Edge / Service','outbox.py, models.py\nviews.py',''],['F3','날짜·동물 종류 조합 검색','기록에서 필요한 장면 찾기','Service / Client','views.py\nMainActivity.java','']],1):
    for col,value in enumerate(values):cell(12,row,col,value,11)
settext(12,4,'기존 ROI·재시도·확인 UI 자체는 새 기능으로 세지 않음\n기존02 대비 새로 추가한 동작만 F1~F3으로 구분',14,pos=(.63,1.25,9.4,.8))

# Duplicate the required two pages for each additional free feature.
for target,source in [(23,13),(24,14),(25,13),(26,14)]:
    slides[target]=copy.deepcopy(slides[source])
    parts[f'ppt/slides/_rels/slide{target}.xml.rels']=parts[f'ppt/slides/_rels/slide{source}.xml.rels']
    rels=E.fromstring(parts[f'ppt/slides/_rels/slide{target}.xml.rels'])
    for r in list(rels):
        if r.get('Type','').endswith('/notesSlide'):rels.remove(r)
    parts[f'ppt/slides/_rels/slide{target}.xml.rels']=E.tostring(rels,encoding='utf-8',xml_declaration=True)

features=[(13,14,'F1','시간 조건으로 반복 감지 억제',[
    '직접 제공한 6.57초 영상에서 기존 0→1 전환 9회. 짧은 미검출마다 재진입으로 처리한다. Codex가 로컬에서 측정했고 학생 직접 관찰은 확인 전이다.',
    'confidence 0.5 이상 3프레임을 연속 확인하고, 3초 미검출 후 재등록한다. 개체 추적은 계획 범위 밖이며 같은 종의 신원 구별 없이 중복 장면을 줄이는 시간 조건을 선택했다.',
    'Edge_System/detection.py:13, OccupancyDetector\nEdge_System/detection.py:27, update()\nService / Client: 공통 이벤트 등록·조회 사용',
    '기존02의 즉시 0→1 규칙·ROI·COCO 추론을 참고. 새 count / occupied / last_seen 상태를 작성했다. ROI 자체는 기존 기능. 핵심 코드 캡처는 추가 확보가 필요하다.',
    '같은 종류 여러 마리를 구별하지 않는다. 3초 이내 실제 퇴장·재진입은 하나로 묶을 수 있다. 짧은 영상 1개 결과를 일반 성능으로 해석할 수 없다.'
]),(23,24,'F2','응답 유실 시 중복 저장 방지',[
    '기존02 outbox는 서버 등록 뒤 응답만 유실되면 같은 사진을 다시 생성할 수 있었다. 문제를 전송 실패와 응답 유실로 구분했다.',
    'Edge UUID를 서버 owner와 함께 유일키로 사용. 재전송은 기존 ID를 200으로 반환하고 내용이 다른 UUID 재사용은 409로 거부한다. 서버 도착 전 사전 조회만 하는 방법은 경쟁 요청을 막지 못한다.',
    'Edge_System/outbox.py:29 enqueue / :57 flush\nService_System/events/models.py: Event.Meta\nService_System/events/views.py:65 create / :84 replay',
    '기존 디스크 대기 기능은 기본으로 유지. 서버의 owner+UUID 제약·200 재응답·409 충돌, 최대 5회와 재시도 간격은 신규 작성했다.',
    '5회 실패나 인증 오류는 파일을 보존하고 --retry-failed로 재시도한다. 보안키 교체 후에는 이전 키에 묶인 대기열을 따로 처리해야 한다. 동시 생성 경쟁은 운영 DB에서 추가 검증 필요.'
]),(25,26,'F3','날짜·동물 종류 조합 검색',[
    '기존02의 문자열 검색과 미확인 필터만으로는 촬영 날짜와 고양이·강아지 분류를 함께 지정하기 어렵다. 검색 시간의 사용자 측정값은 확보하지 않았다.',
    'captured_at은 Asia/Seoul 날짜로 해석하고 class_name을 cat/dog로 제한한다. 서버에서 조합 필터를 적용해 Android에 페이지 목록을 보낸다. 앱에서 현재 페이지만 걸러내는 대안은 이전 기록을 누락한다.',
    'Service_System/events/views.py:22 filtered_events\nClient_System/app/src/main/java/kr/ac/petlog/\nMainActivity.java:105 listScreen / :125 load',
    '기존02의 확인 상태 UI는 공통 기능으로 유지. 신규 범위는 구조화한 date·class_name 필터, 잘못된 필터 400, Java 날짜 선택·동물 선택의 조합 요청이다.',
    '한국 시간 하루 기준이며 다중 시간대 선택은 제공하지 않는다. 사진 내용 자체를 의미 검색하지 않는다. 사용자 탐색 시간 개선은 아직 측정하지 않았다.'
])]
for desc,evidence,num,title,rows in features:
    settext(desc,3,f'자유 기능 {num}: {title}',20)
    cell(desc,0,1,'구현 내용과 기존 코드의 차이',11)
    for row,text in enumerate(rows,1):cell(desc,row,1,text,11)
    settext(evidence,3,f'자유 기능 {num}: 동작 증빙',20)
    if num=='F1':texts=['적용 전\n같은 영상·신뢰도에서 0→1 전환 9회\n비교 실행 캡처 추가 필요','적용 후\n연속 3프레임·3초 미검출 조건 1회\n실제 업로드 1건, 대기 0건','정상 사례\n영상 프레임 100에서 강아지 진입\n신뢰도 0.594, 이벤트 ID 1','예외 사례\n단위 테스트에서 구역 밖·0.49·2프레임 감지는 0건\n실제 촬영 예외 영상 증빙은 추가 필요']
    elif num=='F2':texts=['적용 전\n기존02 코드상 응답 유실 중복 가능\n이전 시스템 재현 캡처 추가 필요','적용 후\n동일 owner+UUID POST 반복 시 201/200\n서버 저장 1건 (자동 테스트)','정상 사례\n연결 실패 후 대기열 유지, 재접속 후 전송\n재시작 내구성 테스트 통과','예외 사례\n다른 payload 같은 UUID는 409\n401은 blocked, 파일 보존\n실행 화면 증빙 추가 필요']
    else:texts=['적용 전\n이전02에는 date·class_name 조합 필터 없음\n탐색 소요 시간은 미측정','적용 후\n날짜·종류·상태를 서버에서 조합\n타임존·잘못된 필터 자동 테스트 통과','정상 사례\nAndroid에서 날짜·동물 필터 후 사진 조회\n확인 상태 서버 저장','예외 사례\n잘못된 날짜·종류는 HTTP 400\n결과 0건은 빈 목록 안내\n오류 입력 실제 실행 캡처 추가 필요']
    for id,text in zip([4,5,6,7],texts):settext(evidence,id,text,12)
    if num=='F1':
        settext(evidence,4,'적용 전: 실제 영상으로 자동 등록 9건\n기존02의 0→1 전환 규칙',12)
        settext(evidence,5,'적용 후: 같은 영상의 자동 등록 1건\n연속 3프레임·3초 미감지 조건',12)
        addimage(evidence,'docs/evidence/f1-before.png',.75,2.0,4.4,1.65)
        addimage(evidence,'docs/evidence/f1-after.png',5.62,2.0,4.4,1.65)


# Connection evidence and scenario use actual views, never synthetic mockups.
settext(15,4,'같은 데이터: 5579 dog / rest. 실제 영상에서 자동 생성한 이벤트\n클라우드 동작·UUID 연결 상태는 아래에 실제 확인한 범위만 기재',13,pos=(.63,1.25,9.5,.9))
settext(15,5,'① Edge\n실제 영상 197프레임 추론·POST\n터미널 캡처는 미확보',12)
settext(15,7,'② Service\n'+('PythonAnywhere HTTPS' if cloud else '현재 로컬 검증')+'\n5579 dog / rest',12)
settext(15,9,'③ Client\n인증 목록·상세·확인 상태\n계측 테스트 및 실제 화면',12)
addimage(15,'docs/evidence/service-cloud-detail.png' if cloud else 'docs/evidence/service-local-detail.png',3.95,3.25,2.9,2.7)
addimage(15,'docs/evidence/android-list.png',7.25,3.15,2.85,3.0)
clear_content(16);settext(16,3,'사용자 시나리오 (실제 Android UI)',20,pos=(.63,.66,9.4,.45))
for x,title,file in [(.65,'1. 목록과 필터','android-list.png'),(4.05,'2. 감지 사진 상세','android-detail.png'),(7.45,'3. 확인 상태 저장','android-reviewed.png')]:
    addtext(16,title,x,1.2,2.7,.4,14);addimage(16,'docs/evidence/'+file,x,1.8,2.7,4.65)

# Actual commit hashes, no invented historical development dates.
log=subprocess.check_output(['git','log','--date=short','--format=%h %ad %s'],cwd=ROOT,text=True).splitlines()
commit_map={'외부 원본 코드 가져오기':'af7d7bb','기본 요구조건 구현':'950adbb / b8fba95','자유 기능 구현 (F1~F3)':'77321ce / 950adbb','수정, 오류 해결':'580ef03'}
for row,(stage,hashes) in enumerate(commit_map.items(),1):
    cell(17,row,0,stage,11);cell(17,row,1,hashes,10);cell(17,row,2,'2026-12-01',10);cell(17,row,3,{'외부 원본 코드 가져오기':'기존02 비교 원본 분리','기본 요구조건 구현':'이벤트 서버·Java 앱','자유 기능 구현 (F1~F3)':'시간 조건·중복키·조합 필터','수정, 오류 해결':'PATCH 오류·Android 호환'}[stage],11)
settext(17,5,'실제 로컬 개발 커밋 '+str(max(0,len(log)-1))+'회\n'+ '\n'.join(log[:7])+'\n\ngit log 터미널 실행 캡처는 미확보\n커밋 해시·날짜는 실제 Git에서 읽음',11,pos=(.63,3.8,9.5,2.7))
for row,text in enumerate(['Android 목록·상태 처리는 성공했지만 사진이 비어 보임. 실제 요청은 HTTP 406. 수정 전 앱 화면을 별도로 보존했다.','Accept: image/*를 DRF JSON 렌더러가 거부해 FileResponse까지 도달하지 못함. Django 실제 요청 로그와 에뮬레이터 화면으로 원인 확인.','events/negotiation.py, PrivateImageNegotiation 추가. events/views.py의 두 image action에만 적용. 오류는 JSON, 정상 사진은 JPEG/PNG.','이미지 테스트에서 image/* 헤더를 포함해 HTTP 200 확인. Android 계측 테스트는 ImageView 실제 표시까지 확인. 수정 전후 실제 캡처는 마지막 오류 해결 부록에 첨부.'],1):cell(18,row,1,text,11)
settext(19,4,'AI 사용 내용을 실제 수행 주체와 구분\n학생의 직접 코드 검토·수정·구두 설명 준비는 제출 전 확인 필요',14,pos=(.63,1.25,9.4,.8))
ai=[['OpenAI Codex','Edge / Django / Java 앱 전체 구현\n기존02와 신규 기능 비교','Django 22개 / Edge 16개\n실제 영상·Android 계측','학생 직접 코드 수정은 미확인\n영상 제공·배포 선택·로그인은 학생 수행'],['OpenAI Codex','오류 수정 및 배포 준비\nnegotiation.py, Api.java 등','406 이미지 오류 재현·수정\n실제 화면 비교','Codex가 수정한 내용을\n학생 직접 수정으로 기재하지 않음'],['OpenAI Codex','보고서 템플릿 작성·점검','원본 작성 규칙 유지\n표·캡처·영상 포함 여부 검사','제출 전 상태표에서\n남은 증빙을 직접 확인']]
for row,values in enumerate(ai,1):
    for col,text in enumerate(values):cell(19,row,col,text,11)
settext(20,4,'본인 영상으로 Edge → Service → Client 구동을 기록하는 1~3분 데모\n현재 내장 여부: 최종 점검표 참조',15,pos=(.63,1.25,9.4,1.0))
settext(20,6,'미완료: 실제 1~3분 구동 MP4 내장\nmacOS 화면 녹화 도구 연결이 시간 초과되어 확보하지 못함\n원본 반려동물 6.57초 영상은 구동 데모를 대신할 수 없음',16,'A1453D',pos=(.8,3.0,9.0,1.5))
settext(21,4,'결론\n같은 실제 영상에서 0→1 전환 9회를 시간 조건 1회로 줄였다.\nEdge 자동 등록부터 인증 이미지 API와 Android 확인 상태 저장을 구현했다.\n\n한계\n6.57초 영상 1개, 같은 종류 개체 구분 불가, 짧은 재진입 병합 가능.\n실제 웹캠·장시간 운영·학생 직접 관찰과 구두 확인 준비는 별도 필요.\n\n기대효과\n감지 순간을 날짜·종류로 찾고 확인 상태를 저장할 수 있다.\n이용자 탐색 시간이나 장기간 정확도 개선은 아직 측정하지 않았다.',16,pos=(.63,1.25,9.4,5.25))
settext(22,4,'서비스 URL: '+server+(' (배포 확인)' if cloud else ' (배포 진행 중)')+'\n소스코드 git: https://github.com/5eungwon/mwp-finalexam\n원격 push 여부는 최종 점검표에 구분',13,pos=(.63,1.23,9.4,1.05))
settext(22,24,'Edge_System / Service_System / Client_System 대소문자 준수\nREADME 실행 명령·환경변수명, url.txt, 실제 커밋, 자동 테스트 보고서 포함\n보안키는 Git에 포함하지 않음. 조회용 접근 정보는 비공개로 전달',10,pos=(.63,6.0,9.4,.6))

# Full-size code evidence is kept outside the required descriptive table cells.
for target in [27,28,29,30]:
    slides[target]=copy.deepcopy(slides[6])
    rels=E.fromstring(parts['ppt/slides/_rels/slide6.xml.rels'])
    for r in list(rels):
        if r.get('Type','').endswith('/notesSlide'):rels.remove(r)
    parts[f'ppt/slides/_rels/slide{target}.xml.rels']=E.tostring(rels,encoding='utf-8',xml_declaration=True)
    clear_content(target)
for target,num,path,desc in [(27,'F1','code-f1.png','Edge_System/detection.py, update(), 46~57행'),(28,'F2','code-f2.png','Service_System/events/views.py, create() / replay(), 65~95행'),(29,'F3','code-f3.png','Service_System/events/views.py, filtered_events(), 22~37행')]:
    settext(target,3,f'부록: {num} 핵심 코드 (실제 편집기 캡처)',20,pos=(.63,.66,9.4,.45))
    addtext(target,desc,.63,1.14,9.4,.4,12)
    addimage(target,'docs/evidence/'+path,.63,1.62,9.5,5.25)
settext(30,3,'부록: HTTP 406 이미지 오류 수정 전후',20,pos=(.63,.66,9.4,.45))
addtext(30,'수정 전: 로컬 API 406, 사진 빈 화면',1.1,1.17,4.2,.45,14)
addtext(30,'수정 후: 클라우드 API 200, 사진 표시',5.7,1.17,4.4,.45,14)
addimage(30,'docs/evidence/android-image-before-fix.png',1.2,1.85,3.5,4.9)
addimage(30,'docs/evidence/android-detail.png',5.9,1.85,3.5,4.9)
cell(13,4,1,'기존02의 즉시 0→1 규칙·ROI·COCO 추론을 참고. 새 count / occupied / last_seen 상태를 작성했다. ROI 자체는 기존 기능이며 핵심 코드의 실제 편집기 캡처는 부록에 포함했다.',11)
settext(24,5,'적용 후\n실제 HTTP 201 저장 직후 응답 1회 유실\n같은 UUID 재전송 200, 저장 1건 유지',12)
settext(24,6,'정상 사례\n본인 영상 프레임 100의 감지 사진\nOutbox 재시작 후 서버 기존 ID로 확인\n실제 전송 검증 기록과 코드 캡처 포함',12)
settext(24,7,'예외 사례\n동일 UUID의 다른 제목은 실제 HTTP 409\n401은 blocked, 파일 보존\n응답 화면 캡처는 추가 확보 필요',12)
settext(26,6,'정상 사례\nAndroid에서 오늘·강아지 필터 조합\n사진 조회와 확인 상태 저장',12)
settext(26,7,'예외 사례\n고양이 필터는 0건, 빈 목록 안내\n잘못된 보안키는 실제 연결 실패 안내',12)
addimage(26,'docs/evidence/android-filter-dog.png',.8,5.0,3.8,1.5)
addimage(26,'docs/evidence/android-filter-empty.png',5.7,5.0,2.0,1.5)

# Final genuine execution evidence, retained at full resolution in appendices.
clear_content(9,keep=(2,))
addtext(9,'YOLOv5n 공식 v7.0 ONNX / COCO 80클래스 추론\n기록 대상 cat·dog / 클래스 점유 변화 / HTTP multipart POST',.63,1.25,9.4,.9,15)
addimage(9,'docs/evidence/edge-terminal.png',.63,2.3,9.4,3.9)
addtext(9,'실제 영상 197프레임, 전체 검출 459개, 이벤트 1건, HTTP 201 / ID 4 / 대기 0건\n구현: yolo.py detect(), detection.py update(), outbox.py flush(). 확대 증빙은 부록.',.63,6.35,9.4,.55,11)
settext(7,4,'제공 영상 로컬 측정: 197프레임 / 30fps / 6.57초\n동일 모델·신뢰도 0.5에서 기존 0→1 규칙 9회, 새 시간 조건 1회\n강아지 검출 35프레임. 짧은 미검출마다 기존 규칙의 재진입 반복.\n\n측정: Codex가 기존02 전환 규칙을 같은 YOLO 출력에 적용.\n학생의 ch08 직접 실행·관찰은 별도 확인 필요.',14,pos=(.63,1.22,9.4,2.0))
settext(14,6,'정상: 영상 프레임 100에서 강아지 진입\n신뢰도 0.594 / 이벤트 ID 4\nHTTP 201, 대기 0건 (확대: Edge 부록)',12)
settext(14,7,'예외: 같은 실제 영상, ROI 좌상단 5%\n197프레임 추론 결과 이벤트 0건\n실제 터미널 캡처는 예외 부록',12)
settext(24,4,'적용 전: 기존02 원본 재전송 로직 실행\n실제201 응답 유실 뒤 재전송201\n동일 사진이 별도 ID 2건으로 저장',12)
settext(24,7,'예외: 다른 제목으로 같은 UUID 재사용409\n401은 blocked·파일 보존 (단위 테스트)\n실제 응답 화면은 재전송 부록',12)
settext(15,4,'5579 dog / rest · 이벤트 #4 · 2026-12-01 13:24:03 KST\nUUID: ec2d44a1-2bbf-45e7-86e5-fcaf661f7ddb',13,pos=(.63,1.25,9.5,.9))
settext(15,5,'① Edge\n원본 영상 자동 추론 → POST\nHTTP 201 / ID 4',12)
addimage(15,'docs/evidence/edge-terminal.png',.65,3.25,2.9,2.7)
settext(15,7,'② Service\nPythonAnywhere HTTPS\n같은 ID·UUID·촬영 시각',12)
settext(15,9,'③ Client\n목록·상세의 같은 이벤트 #4\n확인 상태 서버 저장',12)
settext(17,5,'캡처 시점 개발 커밋8회(초기화 제외). 이후 보완 커밋은 Git 이력 참조. 전체 확대는 부록.',11,pos=(.63,3.7,9.5,.4))
addimage(17,'docs/evidence/git-log.png',.63,4.2,9.5,2.6)
# Extra full-size actual captures preserve small text readability.
for target,title,file,desc in [(31,'Edge 실제 클라우드 전송','edge-terminal.png','본인 촬영 영상 / 5579 / 이벤트 #4 / 201 / 대기 0'),(32,'F2 실제 응답 유실 전후','f2-terminal.png','기존02 원본 2건 / 신규 UUID 재전송 1건 / 다른 내용은409'),(33,'F1 실제 구역 밖 입력','f1-exception.png','같은 197프레임 / ROI [0,0,0.05,0.05] / 이벤트 0건'),(34,'실제 git log 실행','git-log.png','경로·날짜·실제 단계별 커밋. 개발 날짜를 소급하지 않음')]:
    slides[target]=copy.deepcopy(slides[6]);rels=E.fromstring(parts['ppt/slides/_rels/slide6.xml.rels'])
    for r in list(rels):
        if r.get('Type','').endswith('/notesSlide'):rels.remove(r)
    parts[f'ppt/slides/_rels/slide{target}.xml.rels']=E.tostring(rels,encoding='utf-8',xml_declaration=True)
    clear_content(target);settext(target,3,'부록: '+title,20,pos=(.63,.66,9.4,.45))
    addtext(target,desc,.63,1.14,9.4,.4,12)
    addimage(target,'docs/evidence/'+file,.63,1.62,9.5,5.25)

# OOXML video object, with both internal video and media relationships.
# Format reference: Microsoft Learn, Add a video to a slide in a presentation.
demo=ROOT/'deliverables/demo.mp4'
if demo.exists():
    clear_content(20);settext(20,3,'데모: 실제 Edge → Service → Android',20)
    addtext(20,'본인 촬영 영상으로 자동 감지한 같은 이벤트. 클릭하여 재생.\n실제 화면 녹화를 순서대로 이어 붙임. 무음 / 화면 합성 없음.',.63,1.23,9.4,.8,14)
    addimage(20,'docs/evidence/service-cloud-detail.png',.85,2.2,9.1,4.45)
    pic=slides[20].find('./p:cSld/p:spTree',NS).findall('p:pic',NS)[-1]
    nv=pic.find('p:nvPicPr',NS);prop=nv.find('p:cNvPr',NS);prop.set('name','PetLog actual demo.mp4')
    E.SubElement(prop,q('a','hlinkClick'),{q('r','id'):'','action':'ppaction://media'})
    app=nv.find('p:nvPr',NS);E.SubElement(app,q('a','videoFile'),{q('r','link'):'rIdPetLogVideo'})
    ext=E.SubElement(E.SubElement(app,q('p','extLst')),q('p','ext'),{'uri':'{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}'})
    E.SubElement(ext,'{http://schemas.microsoft.com/office/powerpoint/2010/main}media',{q('r','embed'):'rIdPetLogMedia'})
    relpath='ppt/slides/_rels/slide20.xml.rels';rels=E.fromstring(parts[relpath])
    for rid,typ in [('rIdPetLogVideo',NS['r']+'/video'),('rIdPetLogMedia','http://schemas.microsoft.com/office/2007/relationships/media')]:
        E.SubElement(rels,'{'+REL+'}Relationship',{'Id':rid,'Type':typ,'Target':'../media/petlog-demo.mp4'})
    parts[relpath]=E.tostring(rels,encoding='utf-8',xml_declaration=True);parts['ppt/media/petlog-demo.mp4']=demo.read_bytes()
    # Native PowerPoint-generated timing: make the first presentation click
    # start the actual embedded media rather than advancing to the next slide.
    timing=E.parse(ROOT/'scripts/assets/video-click-timing.xml').getroot()
    for target in timing.findall('.//p:spTgt',NS):target.set('spid',prop.get('id'))
    slides[20].append(timing)

cell(13,3,1,'Edge_System/detection.py:27 update()\nService_System/events/views.py:65 create()\nClient_System/app/src/main/java/kr/ac/petlog/MainActivity.java:125 load(), :165 detailScreen() (공통 조회)',10)
cell(23,3,1,'Edge_System/outbox.py:29 enqueue(), :57 flush()\nService_System/events/models.py:24 Event.Meta\nService_System/events/views.py:65 create(), :84 replay()\nClient는 전송에 관여하지 않으며 공통 load()로 저장 결과 조회',10)

# Compact the 14-row condition matrix without deleting template rows or grader cells.
for row,tr in enumerate(tbl8.findall('a:tr',NS)):
    tr.set('h',inch(.4 if row==0 else (.36 if row>=11 else .29)))
    for col,tc in enumerate(tr.findall('a:tc',NS)):
        tx=tc.find('a:txBody',NS);text='\n'.join(''.join(n.text or '' for n in p.findall('.//a:t',NS)) for p in tx.findall('a:p',NS))
        body_text(tx,text,8.5 if row==0 else (7 if col==4 else 8),'FFFFFF' if row==0 else '263B55',row==0)
        bp=tx.find('a:bodyPr',NS);bp.attrib.update(lIns='30000',rIns='30000',tIns='10000',bIns='10000')
        tc.find('a:tcPr',NS).attrib.update(marL='30000',marR='30000',marT='0',marB='0')
        for pp in tx.findall('a:p/a:pPr',NS):
            for child in list(pp):
                if child.tag in [q('a','lnSpc'),q('a','spcBef'),q('a','spcAft')]:pp.remove(child)
            spacing=E.Element(q('a','lnSpc'));E.SubElement(spacing,q('a','spcPct'),{'val':'100000'});pp.insert(0,spacing)
frame=slides[8].find('.//p:graphicFrame/p:xfrm',NS);frame.find('a:off',NS).set('y',inch(1.25));frame.find('a:ext',NS).set('cy',inch(4.74))
settext(8,6,'판정 칸은 공란. 구현 위치는 저장소 기준 경로. PythonAnywhere: 배포 확인',9,pos=(.5,6.45,9.8,.3))
# Evidence crops are native PowerPoint views of the same original capture bytes.
addimage(14,'docs/evidence/edge-terminal.png',.75,4.95,4.4,1.5)
addimage(14,'docs/evidence/f1-exception.png',5.65,4.95,4.4,1.5,crop=(0,0,0,.6))
addimage(24,'docs/evidence/f2-terminal.png',.75,2.05,4.4,1.6,crop=(0,.08,0,.55))
addimage(24,'docs/evidence/f2-terminal.png',5.65,2.05,4.4,1.6,crop=(0,.43,0,0))
addimage(24,'docs/evidence/edge-terminal.png',.75,5.0,4.4,1.5)
addimage(24,'docs/evidence/f2-terminal.png',5.65,5.0,4.4,1.5,crop=(0,.43,0,0))
addimage(26,'docs/evidence/service-cloud-filter.png',5.65,2.05,4.4,1.6)

settext(26,6,'정상: 오늘·강아지 필터로 사진 조회\n확인 완료 상태 서버 저장',12)
settext(26,7,'예외: 고양이 0건 → 빈 목록 안내\n잘못된 보안키 → 연결 실패 안내',12)
addtext(31,'감지 이벤트 출력 → HTTP 201 확인: 2.286초 (이 실행 1회, Android 조회 지연은 별도)',.63,6.83,9.4,.3,10)

# Original assessment02 was executed separately, preserving its source and DB.
addimage(26,'docs/evidence/f3-before.png',.75,2.05,4.4,1.6)
addimage(26,'docs/evidence/android-auth-error.png',7.9,5.0,2.0,1.5)
settext(7,4,'실제 촬영 영상: 197프레임 / 30fps / 6.57초\n동일 YOLOv5n 출력에서 기존02 원본 자동 등록9건, 새 시간 조건1건.\n강아지 검출35프레임. 짧은 미검출마다 기존 규칙의 재진입 반복.\n\nCodex가 기존02 서버·ChangeDetection을 별도 사본으로 실행.\n추론 입력은 ONNX 어댑터, 제목5579 추가. 학생 직접 관찰은 확인 필요.',14,pos=(.63,1.22,9.4,2.0))
# Replace the earlier local-only screenshot on the necessity page.
for pic in list(slides[7].find('./p:cSld/p:spTree',NS).findall('p:pic',NS)):
    slides[7].find('./p:cSld/p:spTree',NS).remove(pic)
addimage(7,'docs/evidence/f3-before.png',.63,3.3,9.5,3.1)
for target,title in [(35,'F3 실제 필터와 오류 화면'),(36,'기존02 원본 실행 화면')]:
    slides[target]=copy.deepcopy(slides[6]);rels=E.fromstring(parts['ppt/slides/_rels/slide6.xml.rels'])
    for r in list(rels):
        if r.get('Type','').endswith('/notesSlide'):rels.remove(r)
    parts[f'ppt/slides/_rels/slide{target}.xml.rels']=E.tostring(rels,encoding='utf-8',xml_declaration=True)
    clear_content(target);settext(target,3,'부록: '+title,20,pos=(.63,.66,9.4,.45))
for x,title,file in [(.65,'오늘·강아지','android-filter-dog.png'),(4.05,'고양이: 빈 목록','android-filter-empty.png'),(7.45,'잘못된 보안키','android-auth-error.png')]:
    addtext(35,title,x,1.2,2.7,.4,14);addimage(35,'docs/evidence/'+file,x,1.8,2.7,4.65)
addtext(36,'격리된 기존02 Django 원본 / 같은 영상 자동 등록9건 / 문자열 검색·미확인 필터',.63,1.2,9.4,.5,12)
addimage(36,'docs/evidence/f3-before.png',.63,1.85,9.5,4.95)

# Keep every stage caption tied to the latest automatically generated demo event.
demo_event=json.loads((ROOT/'docs/verification/demo-event.json').read_text())
for slide in slides.values():
    for node in slide.findall('.//a:t',NS):
        if node.text:
            node.text=node.text.replace('#4','#'+str(demo_event['id'])).replace('ID 4','ID '+str(demo_event['id'])).replace('ec2d44a1-2bbf-45e7-86e5-fcaf661f7ddb',demo_event['client_event_id']).replace('2026-12-01 13:24:03','2026-12-01 13:41:15')

# Speaker notes trace actual code and external implementation references.
for i in range(1,23):
    if i==3:continue
    source_note(i,'출처: 제공 계획서 및 보고서 양식 v2.0. 구현 근거: 현재 저장소 소스와 docs/verification/.\n기존 코드 차이: docs/code-provenance.md. AI 수행 범위: docs/ai-usage.md.\n공식 모델: https://github.com/ultralytics/yolov5/tree/v7.0\n배포: https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/\n학생 직접 관찰/검토 여부를 Codex 수행과 혼동하지 않음. 미확보 캡처를 로그 화면이나 합성 이미지로 대신하지 않음.')

# Keep the supplied requirement text above the footer and the Android caption
# below, rather than over, the original full-resolution screenshot.
for node in shape(slides[4],4).iter():
    if node.get('sz'):node.set('sz','1400')
settext(11,5,'3.3. 필터·상세·확인 UI\nMainActivity.java, load / detailScreen',12,pos=(.55,6.35,9.5,.55))

# Insert cloned feature pairs before connection evidence; preserve other order.
order=list(range(1,15))+[23,24,25,26]+list(range(15,23))+[27,28,29,30,31,32,33,34,35,36]
pres=E.fromstring(parts['ppt/presentation.xml']);ids=pres.find('p:sldIdLst',NS);rels=E.fromstring(parts['ppt/_rels/presentation.xml.rels'])
existing={int(r.get('Target').split('slide')[-1].split('.')[0]):r.get('Id') for r in rels if r.get('Type','').endswith('/slide')}
for i in [23,24,25,26,27,28,29,30,31,32,33,34,35,36]:
    rid='rIdPetLogSlide'+str(i);existing[i]=rid;E.SubElement(rels,'{'+REL+'}Relationship',{'Id':rid,'Type':NS['r']+'/slide','Target':f'slides/slide{i}.xml'})
for child in list(ids):ids.remove(child)
for number,i in enumerate(order,256):E.SubElement(ids,q('p','sldId'),{'id':str(number),q('r','id'):existing[i]})
# Disable automatic compression while embedding the original capture bytes.
pres.set('autoCompressPictures','0');parts['ppt/presentation.xml']=E.tostring(pres,encoding='utf-8',xml_declaration=True);parts['ppt/_rels/presentation.xml.rels']=E.tostring(rels,encoding='utf-8',xml_declaration=True)
types=E.fromstring(parts['[Content_Types].xml'])
for i in [23,24,25,26,27,28,29,30,31,32,33,34,35,36]:E.SubElement(types,'{'+CT+'}Override',{'PartName':f'/ppt/slides/slide{i}.xml','ContentType':'application/vnd.openxmlformats-officedocument.presentationml.slide+xml'})
if demo.exists():E.SubElement(types,'{'+CT+'}Default',{'Extension':'mp4','ContentType':'video/mp4'})
if not any(n.get('Extension')=='png' for n in types):E.SubElement(types,'{'+CT+'}Default',{'Extension':'png','ContentType':'image/png'})
parts['[Content_Types].xml']=E.tostring(types,encoding='utf-8',xml_declaration=True)
for i,slide in slides.items():
    # Office repaired redundant paragraph-end formatting and empty runs.
    # Removing these defaults was verified to open without a repair dialog.
    for parent in slide.iter():
        for child in list(parent):
            if child.tag in {q('a','endParaRPr'),q('a','noAutofit')} or (child.tag==q('a','r') and not ''.join(child.itertext())):
                parent.remove(child)
    for text_node in slide.findall('.//a:t',NS):
        text_node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    parts[f'ppt/slides/slide{i}.xml']=E.tostring(slide,encoding='utf-8',xml_declaration=True)
output=ROOT/'FinalTerm 보고서.pptx'
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as result:
    for name,data in parts.items():
        # OPC parsers in Office/LibreOffice expect these metadata roots unprefixed.
        if name=='[Content_Types].xml' or name.endswith('.rels'):
            data=data.replace(b'xmlns:ns0=',b'xmlns=').replace(b'<ns0:',b'<').replace(b'</ns0:',b'</')
        result.writestr(name,data)
if (ROOT/'docs/verification/student-observation.json').exists():
    subprocess.run([sys.executable,str(ROOT/'scripts/update_student_report.py')],check=True)
print(output)
print('Slides:',len(order),'native tables and source master retained')
