from pathlib import Path
import hashlib
import requests
from .yolo import MODEL_SHA256

def main():
    target = Path(__file__).with_name('models') / 'yolov5n.onnx'
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == MODEL_SHA256:
        print('Official YOLOv5n v7.0 model checksum verified.');return
    response = requests.get('https://github.com/ultralytics/yolov5/releases/download/v7.0/yolov5n.onnx',timeout=(10,120))
    response.raise_for_status()
    if hashlib.sha256(response.content).hexdigest() != MODEL_SHA256:
        raise ValueError('Official model checksum mismatch')
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_suffix('.tmp');temporary.write_bytes(response.content);temporary.replace(target)
    print('Official YOLOv5n v7.0 model downloaded and verified.')

if __name__ == '__main__':main()
