"""Official YOLOv5n v7.0 COCO-80 ONNX, executed by OpenCV DNN.

Letterboxing and class-wise NMS adapted from assessment02/detect.py.
"""
from pathlib import Path
import hashlib
import cv2
import numpy as np
from .coco import NAMES
from .detection import Detection

MODEL_SHA256 = '04f0e55c26f58d17145b36045780fe1250d5bd2187543e11568e5141d05b3262'


class YoloV5:
    def __init__(self, weights=None):
        self.weights = Path(weights) if weights else Path(__file__).with_name('models') / 'yolov5n.onnx'
        if not self.weights.is_file():
            raise FileNotFoundError('Run: python -m Edge_System.download_model')
        if hashlib.sha256(self.weights.read_bytes()).hexdigest() != MODEL_SHA256:
            raise ValueError('Expected official YOLOv5n v7.0 COCO-80 model checksum')
        self.net = cv2.dnn.readNetFromONNX(str(self.weights))
        self.names = NAMES

    def detect(self, frame):
        height, width = frame.shape[:2]
        ratio = min(640 / width, 640 / height)
        sw, sh = round(width * ratio), round(height * ratio)
        px, py = (640-sw)//2, (640-sh)//2
        canvas = np.full((640,640,3), 114, dtype=np.uint8)
        canvas[py:py+sh, px:px+sw] = cv2.resize(frame,(sw,sh))
        self.net.setInput(cv2.dnn.blobFromImage(canvas, 1/255., (640,640), swapRB=True))
        rows = self.net.forward()[0]
        if rows.ndim != 2 or rows.shape[1] != 85:
            raise ValueError('Expected YOLOv5 COCO 80-class output [1,N,85]')
        candidates = {}
        for row in rows:
            cid = int(np.argmax(row[5:]))
            confidence = float(row[4] * row[5+cid])
            if confidence < .25:
                continue
            cx, cy, bw, bh = [float(x) for x in row[:4]]
            x1, y1 = max(0,min(width,(cx-bw/2-px)/ratio)), max(0,min(height,(cy-bh/2-py)/ratio))
            x2, y2 = max(0,min(width,(cx+bw/2-px)/ratio)), max(0,min(height,(cy+bh/2-py)/ratio))
            if x2 > x1 and y2 > y1:
                candidates.setdefault(cid,[]).append(([x1,y1,x2-x1,y2-y1], confidence))
        found = []
        for cid, items in candidates.items():
            boxes, scores = zip(*items)
            for idx in np.asarray(cv2.dnn.NMSBoxes(list(boxes),list(scores),.25,.45)).reshape(-1):
                x,y,bw,bh = boxes[int(idx)]
                found.append(Detection(NAMES[cid],scores[int(idx)],(x/width,y/height,(x+bw)/width,(y+bh)/height)))
        return sorted(found,key=lambda d:-d.confidence)
