import argparse
import hashlib
import json
import os
import re
import time
import uuid
import requests
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .detection import OccupancyDetector
from .outbox import Outbox, validate_server_url


def emit(kind, **fields):
    print(json.dumps({'time': datetime.now().astimezone().isoformat(), 'kind': kind, **fields}, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description='PetLog YOLOv5 class occupancy recorder')
    parser.add_argument('--source', default='0', help='webcam number or own video path')
    parser.add_argument('--config', default=str(Path(__file__).with_name('config.example.json')))
    parser.add_argument('--server', default=os.getenv('PETLOG_SERVER_URL', 'http://127.0.0.1:8000'))
    parser.add_argument('--outbox', default='Edge_System/outbox')
    parser.add_argument('--allow-http', action='store_true')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--realtime', action='store_true', help='pace prerecorded input by source clock')
    parser.add_argument('--flush-only', action='store_true')
    parser.add_argument('--retry-failed', action='store_true')
    parser.add_argument('--weights')
    parser.add_argument('--max-frames', type=int, default=0)
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    zone = config['zone_id']
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', zone):
        parser.error('zone_id must be 1-40 alphanumeric, underscore or hyphen characters')
    detector = OccupancyDetector(classes=config['classes'], roi=config['roi'], confidence=config['confidence'],
                                 consecutive=config['consecutive_frames'], absent_seconds=config['absence_seconds'])
    server = validate_server_url(args.server, args.allow_http)
    token = os.getenv('PETLOG_API_TOKEN', '').strip()
    if not token:
        parser.error('set PETLOG_API_TOKEN (never pass tokens in arguments)')
    identity = requests.get(server + '/api/me/', headers={'Authorization': 'Token ' + token}, timeout=(5,15), allow_redirects=False)
    identity.raise_for_status()
    account = identity.json()['username']
    destination = hashlib.sha256((server + '\0' + account).encode()).hexdigest()[:20]
    outbox = Outbox(Path(args.outbox) / destination)
    for result in outbox.flush(server, token, retry_failed=args.retry_failed):
        emit('upload', **result)
    if args.flush_only:
        emit('summary', pending=len(outbox.pending()))
        return
    import cv2
    from .yolo import YoloV5
    model = YoloV5(args.weights)
    webcam = args.source.isdecimal()
    source = int(args.source) if webcam else args.source
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        raise SystemExit('Cannot open source. Check video path/camera permission.')
    fps = capture.get(cv2.CAP_PROP_FPS) or 30
    if fps <= 0 or fps > 240:
        fps = 30
    started = time.monotonic()
    wall_start = datetime.now(timezone.utc)
    frames = events = detections = 0
    last_flush = 0
    emit('started', source=str(source), path=str(Path.cwd()), owner_tag=config['student_tag'], classes=80,
         roi=config['roi'], record_classes=config['classes'], fps=fps)
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            seconds = time.monotonic() - started if webcam else frames / fps
            if args.realtime and not webcam:
                time.sleep(max(0, started + seconds - time.monotonic()))
            found = model.detect(frame)
            detections += len(found)
            changes = detector.update(found, seconds)
            for det in changes:
                key = str(uuid.uuid4())
                captured = datetime.now(timezone.utc) if webcam else wall_start + timedelta(seconds=seconds)
                metadata = {'client_event_id': key, 'title': f'{config["student_tag"]} {det.class_name} / {zone}',
                            'captured_at': captured.isoformat(), 'class_name': det.class_name,
                            'confidence': det.confidence, 'zone_id': zone}
                encoded, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                if not encoded:
                    raise RuntimeError('JPEG encoding failed')
                outbox.enqueue(metadata, jpeg.tobytes())
                events += 1
                emit('entry', **metadata, source_seconds=round(seconds, 3), frame=frames)
            if changes or time.monotonic() - last_flush >= 2:
                for result in outbox.flush(server, token):
                    emit('upload', **result)
                last_flush = time.monotonic()
            frames += 1
            if args.preview:
                preview = frame.copy()
                h, w = preview.shape[:2]
                r = config['roi']
                cv2.rectangle(preview, (int(r[0]*w), int(r[1]*h)), (int(r[2]*w), int(r[3]*h)), (80, 180, 80), 2)
                for det in found:
                    x1,y1,x2,y2 = det.bbox
                    cv2.rectangle(preview, (int(x1*w),int(y1*h)), (int(x2*w),int(y2*h)), (40,200,240), 2)
                    cv2.putText(preview, f'{det.class_name} {det.confidence:.2f}', (int(x1*w),max(20,int(y1*h))), cv2.FONT_HERSHEY_SIMPLEX,.55,(40,200,240),2)
                cv2.putText(preview, f'PetLog {config["student_tag"]} frames={frames} events={events} COCO=80', (12,24), cv2.FONT_HERSHEY_SIMPLEX,.6,(255,255,255),2)
                cv2.imshow('PetLog live YOLOv5 detection (Q to quit)', preview)
                if cv2.waitKey(1) & 0xff == ord('q'):
                    break
            if args.max_frames and frames >= args.max_frames:
                break
    except KeyboardInterrupt:
        emit('interrupted')
    finally:
        capture.release()
        if args.preview:
            cv2.destroyAllWindows()
    for result in outbox.flush(server, token):
        emit('upload', **result)
    emit('summary', frames=frames, raw_detections=detections, events=events, pending=len(outbox.pending()),
         elapsed_seconds=round(time.monotonic()-started,3), source_seconds=round(frames/fps,3))


if __name__ == '__main__':
    main()
