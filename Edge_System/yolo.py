"""Pinned upstream YOLOv5 v7.0 hub entry point, unfiltered COCO-80 inference."""
from pathlib import Path
from .detection import Detection


class YoloV5:
    def __init__(self, local_repo=None, weights=None, device='cpu'):
        import torch
        if local_repo:
            if not weights:
                raise ValueError('--weights is required with --yolo-repo')
            self.model = torch.hub.load(str(Path(local_repo).resolve()), 'custom', path=str(Path(weights).resolve()), source='local', device=device)
        else:
            self.model = torch.hub.load('ultralytics/yolov5:v7.0', 'yolov5s', pretrained=True, trust_repo=True, device=device)
        self.model.classes = None  # keep all 80 classes, filter only after inference
        self.model.conf = .25
        if len(self.model.names) != 80:
            raise RuntimeError('COCO 80-class weights are required')

    @property
    def names(self):
        return self.model.names

    def detect(self, frame):
        height, width = frame.shape[:2]
        results = self.model(frame[:, :, ::-1])  # OpenCV BGR -> RGB
        found = []
        for x1, y1, x2, y2, confidence, class_id in results.xyxy[0].tolist():
            bbox = tuple(max(0, min(1, value)) for value in (x1/width, y1/height, x2/width, y2/height))
            found.append(Detection(self.model.names[int(class_id)], float(confidence), bbox))
        return found
