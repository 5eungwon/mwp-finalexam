"""Real video + real HTTP, intentionally discard one committed POST response."""
import json
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import cv2
import requests
from Edge_System.yolo import YoloV5
from Edge_System.detection import OccupancyDetector
from Edge_System.outbox import Outbox

ROOT=Path(__file__).resolve().parents[1]

def main():
    token=(ROOT/'.build/private/token').read_text().strip()
    server=os.getenv('PETLOG_SERVER_URL','http://127.0.0.1:8000').rstrip('/')
    import unicodedata
    video=next(p for p in (Path.home()/'Downloads').glob('*.mp4') if '반려' in unicodedata.normalize('NFC',p.name))
    cap=cv2.VideoCapture(str(video));fps=cap.get(cv2.CAP_PROP_FPS);model=YoloV5();detector=OccupancyDetector();frame_no=0
    while True:
        ok,frame=cap.read()
        if not ok:raise RuntimeError('No qualifying event')
        events=detector.update(model.detect(frame),frame_no/fps)
        if events:break
        frame_no+=1
    cap.release();det=events[0];key=str(uuid.uuid4());ok,jpeg=cv2.imencode('.jpg',frame);assert ok
    metadata={'client_event_id':key,'title':'5579 delivery dog','captured_at':datetime.now(timezone.utc).isoformat(),
              'class_name':det.class_name,'confidence':det.confidence,'zone_id':'delivery'}
    class ResponseLost:
        first_status=None
        def post(self,*args,**kwargs):
            response=requests.post(*args,**kwargs);self.first_status=response.status_code
            if response.status_code!=201:response.raise_for_status()
            raise requests.ConnectionError('Intentional response loss after real server commit')
    with tempfile.TemporaryDirectory() as temp:
        box=Outbox(temp);box.enqueue(metadata,jpeg.tobytes());lost=ResponseLost()
        first=box.flush(server,token,now=0,session=lost)
        assert first[0]['status']=='queued' and len(box.pending())==1
        second=Outbox(temp).flush(server,token,now=3)
        assert second[0]['status']=='sent' and second[0]['http']==200 and not box.pending()
    headers={'Authorization':'Token '+token}
    listing=requests.get(server+'/api/events/?zone_id=delivery',headers=headers,timeout=20).json()
    matches=[r for r in listing['results'] if r['client_event_id']==key];assert len(matches)==1
    conflicting=dict(metadata,title='5579 conflict')
    conflict=requests.post(server+'/api/events/',headers=headers,data=conflicting,files={'image':('capture.jpg',jpeg.tobytes(),'image/jpeg')},timeout=20)
    assert conflict.status_code==409
    report={'checked_at':datetime.now().astimezone().isoformat(),'server':server,'client_event_id':key,'event_id':matches[0]['id'],
            'first_real_post_status':lost.first_status,'after_response_loss':first,'retry_result':second,'stored_matching_rows':len(matches),
            'conflict_status':conflict.status_code,'source_frame':frame_no,'real_video':True,'fault':'one real POST response discarded after server commit'}
    (ROOT/'docs/verification/real-delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
