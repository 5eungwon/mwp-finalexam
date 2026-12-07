"""Run the unchanged assessment02 change/outbox code with current YOLO output.
Test adaptation: the title gets 5579; original transition and HTTP code stay intact.
"""
import importlib.util,json,tempfile,unicodedata
from pathlib import Path
from datetime import datetime
import cv2
from Edge_System.yolo import YoloV5
from Edge_System.detection import OccupancyDetector
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('legacy02',ROOT/'reference_code/assessment02/changedetection.py');legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
class MarkedLegacy(legacy.ChangeDetection):
    def _post(self,directory,event):
        event=dict(event,title='5579 baseline '+event['title'])
        return super()._post(directory,event)
video=next((p for p in (Path.home()/'Downloads').glob('*.mp4') if '반려' in unicodedata.normalize('NFC',p.name)),ROOT/'deliverables/input.mp4')
model=YoloV5();new=OccupancyDetector();cap=cv2.VideoCapture(str(video));fps=cap.get(cv2.CAP_PROP_FPS);frame_no=0;ids=[];after=0
with tempfile.TemporaryDirectory() as temp:
    old=MarkedLegacy(model.names,host='http://127.0.0.1:8001',username='petlog5579',password=(ROOT/'.build/private/legacy-password').read_text().strip(),monitored=['dog'])
    while True:
        ok,frame=cap.read()
        if not ok:break
        found=model.detect(frame);present=[int(any(d.class_name==name and d.confidence>=.5 for d in found)) for name in model.names]
        ids.extend(old.add(model.names,present,temp,frame,'rest'));after+=len(new.update(found,frame_no/fps));frame_no+=1
cap.release()
report={'checked_at':datetime.now().astimezone().isoformat(),'actual_legacy_execution':True,'frames':frame_no,'legacy_posts':len(ids),'new_events_same_detections':after,'post_ids':[r['post_id'] for r in ids],'source':'assessment02 original ChangeDetection.add/_enqueue/flush/_post','adapter':'current official YOLOv5n OpenCV ONNX outputs; title prefix 5579 only','legacy_service':'unmodified assessment02 Django copy on 127.0.0.1:8001, isolated DB','execution_actor':'not_collected_by_script'}
(ROOT/'docs/verification/legacy-baseline.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
assert len(ids)==9 and after==1
