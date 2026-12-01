"""Execute unchanged assessment02 outbox against the compatibility API.
Only the authentication header is adapted from old JWT to current Token.
An actual committed HTTP 201 response is deliberately lost, never fabricated.
"""
from pathlib import Path
import importlib.util,json,tempfile,unicodedata
from datetime import datetime
import cv2,requests
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('old02',ROOT/'reference_code/assessment02/changedetection.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
token=(ROOT/'.build/private/token').read_text().strip();origin='https://asdfgh0986.pythonanywhere.com'
video=next(p for p in (Path.home()/'Downloads').glob('*.mp4') if '반려' in unicodedata.normalize('NFC',p.name))
cap=cv2.VideoCapture(str(video));cap.set(cv2.CAP_PROP_POS_FRAMES,100);ok,frame=cap.read();cap.release();assert ok
class HeaderAdapter:
    def __init__(self):self.ids=[];self.statuses=[]
    def post(self,url,**kw):
        kw['headers']['Authorization']='Token '+token
        kw['data']['title']='5579 legacy response-loss dog'
        r=requests.post(url,**kw);r.raise_for_status();self.ids.append(r.json()['id']);self.statuses.append(r.status_code)
        if len(self.ids)==1:raise requests.ConnectionError('deliberately discarded committed 201')
        return r
adapter=HeaderAdapter()
with tempfile.TemporaryDirectory() as temp:
    detector=old.ChangeDetection(['dog'],host=origin,username='petlog5579',password='not-used',monitored=['dog'],session=adapter)
    detector.token='existing-token-via-header-adapter'
    detector.add(['dog'],[1],temp,frame,'baseline-delivery');detector.flush(temp)
assert len(adapter.ids)==2 and adapter.ids[0]!=adapter.ids[1]
report={'checked_at':datetime.now().astimezone().isoformat(),'executed_source':'reference_code/assessment02/changedetection.py (unchanged)','adaptation':'JWT to Token header and 5579 title for current API','fault':'first real 201 response lost after server commit','http_statuses':adapter.statuses,'stored_post_ids':adapter.ids,'stored_rows':len(adapter.ids),'real_video_frame':100}
(ROOT/'docs/verification/legacy-delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
