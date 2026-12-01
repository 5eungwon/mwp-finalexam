"""Class occupancy, not animal identity or tracking."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Detection:
    class_name: str
    confidence: float
    bbox: tuple  # normalized x1,y1,x2,y2


class OccupancyDetector:
    def __init__(self, classes=('cat', 'dog'), roi=(0, 0, 1, 1), confidence=.5, consecutive=3, absent_seconds=3):
        if not classes or not set(classes) <= {'cat', 'dog'}:
            raise ValueError('record classes must be cat/dog')
        if len(roi) != 4 or not all(math.isfinite(x) for x in roi) or not (0 <= roi[0] < roi[2] <= 1 and 0 <= roi[1] < roi[3] <= 1):
            raise ValueError('ROI must be normalized x1,y1,x2,y2 in [0,1]')
        if (not 0 <= confidence <= 1 or not isinstance(consecutive, int) or isinstance(consecutive, bool)
                or consecutive < 1 or not math.isfinite(absent_seconds) or absent_seconds <= 0):
            raise ValueError('invalid detector thresholds')
        self.roi, self.confidence = roi, confidence
        self.consecutive, self.absent_seconds = consecutive, absent_seconds
        self.state = {name: {'count': 0, 'occupied': False, 'last_seen': None} for name in classes}
        self.last_time = None

    def update(self, detections, seconds):
        if not math.isfinite(seconds) or (self.last_time is not None and seconds < self.last_time):
            raise ValueError('frame times must be finite and monotonic')
        self.last_time = seconds
        best = {}
        for det in detections:
            if det.class_name not in self.state or not math.isfinite(det.confidence) or det.confidence < self.confidence:
                continue
            if len(det.bbox) != 4 or not all(math.isfinite(x) for x in det.bbox):
                continue
            x1, y1, x2, y2 = det.bbox
            if not (0 <= x1 <= x2 <= 1 and 0 <= y1 <= y2 <= 1):
                continue
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            if not (self.roi[0] <= cx <= self.roi[2] and self.roi[1] <= cy <= self.roi[3]):
                continue
            if det.class_name not in best or det.confidence > best[det.class_name].confidence:
                best[det.class_name] = det
        events = []
        for name, state in self.state.items():
            if name in best:
                state['last_seen'] = seconds
                state['count'] += 1
                if not state['occupied'] and state['count'] >= self.consecutive:
                    state['occupied'] = True
                    events.append(best[name])
            else:
                state['count'] = 0
                if state['last_seen'] is not None and seconds - state['last_seen'] >= self.absent_seconds:
                    state['occupied'] = False
        return events
