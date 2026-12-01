"""Measure a real video. JSON results do not substitute for execution captures."""
import argparse
import hashlib
import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import cv2
from Edge_System.yolo import YoloV5
from Edge_System.detection import OccupancyDetector

def main():
    parser=argparse.ArgumentParser();parser.add_argument('source');parser.add_argument('--output',default='docs/verification/video-measurement.json');args=parser.parse_args()
    model=YoloV5();detector=OccupancyDetector();cap=cv2.VideoCapture(args.source)
    fps=cap.get(cv2.CAP_PROP_FPS);count=0;previous=False;baseline=0;after=0;dog_frames=0;records=[];latencies=[]
    while True:
        ok,frame=cap.read()
        if not ok:break
        tick=time.perf_counter();found=model.detect(frame);latencies.append((time.perf_counter()-tick)*1000)
        present=any(d.class_name=='dog' and d.confidence>=.5 for d in found)
        if present and not previous:baseline+=1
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
            'scope':'Local measurement on user-supplied video. Not a student-observed ch08 cloud measurement.'}
    target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='frames_detail'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
