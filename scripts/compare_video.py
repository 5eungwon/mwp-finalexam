"""Measure a real video. JSON results do not substitute for execution captures."""
import argparse
import hashlib
import json
import time
import os
import uuid
import requests
from dataclasses import asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
import cv2
from Edge_System.yolo import YoloV5
from Edge_System.detection import OccupancyDetector

def main():
    parser=argparse.ArgumentParser();parser.add_argument('source');parser.add_argument('--output',default='docs/verification/video-measurement.json');parser.add_argument('--publish-baseline',action='store_true');parser.add_argument('--server',default='http://127.0.0.1:8000');args=parser.parse_args()
    model=YoloV5();detector=OccupancyDetector();cap=cv2.VideoCapture(args.source)
    fps=cap.get(cv2.CAP_PROP_FPS);count=0;previous=False;baseline=0;after=0;dog_frames=0;records=[];latencies=[]
    started=datetime.now(timezone.utc);posted=[]
    if args.publish_baseline and not os.getenv('PETLOG_API_TOKEN'):raise ValueError('Set PETLOG_API_TOKEN')
    while True:
        ok,frame=cap.read()
        if not ok:break
        tick=time.perf_counter();found=model.detect(frame);latencies.append((time.perf_counter()-tick)*1000)
        present=any(d.class_name=='dog' and d.confidence>=.5 for d in found)
        if present and not previous:
            baseline+=1
            if args.publish_baseline:
                det=next(d for d in found if d.class_name=='dog' and d.confidence>=.5)
                ok,jpeg=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,95]);assert ok
                data={'client_event_id':str(uuid.uuid4()),'title':f'5579 baseline dog {baseline}',
                      'captured_at':(started+timedelta(seconds=count/fps)).isoformat(),'class_name':'dog','confidence':det.confidence,'zone_id':'baseline'}
                response=requests.post(args.server.rstrip('/')+'/api/events/',data=data,files={'image':('capture.jpg',jpeg.tobytes(),'image/jpeg')},headers={'Authorization':'Token '+os.environ['PETLOG_API_TOKEN']},timeout=15)
                response.raise_for_status();posted.append(response.json()['id'])
        previous=present;dog_frames+=int(present)
        changes=detector.update(found,count/fps);after+=len(changes)
        records.append({'frame':count,'source_seconds':count/fps,'dog_present':present,'events':len(changes),'detections':[asdict(x) for x in found]})
        count+=1
    cap.release()
    report={'measured_at':datetime.now().astimezone().isoformat(),'source_name':Path(args.source).name,
            'input_sha256':hashlib.sha256(Path(args.source).read_bytes()).hexdigest(),'frames':count,'fps':fps,'duration_seconds':count/fps,
            'classes':len(model.names),'model_sha256':hashlib.sha256(model.weights.read_bytes()).hexdigest(),
            'dog_frames_at_0_5':dog_frames,'baseline_class_transitions':baseline,'hysteresis_events':after,
            'inference_mean_ms':sum(latencies)/len(latencies),'frames_detail':records,
            'published_baseline_ids':posted,
            'scope':'Local measurement on user-supplied video. Not a student-observed ch08 cloud measurement.'}
    target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='frames_detail'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
