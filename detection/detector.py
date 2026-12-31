"""YOLO detector (Ultralytics YOLO26s / YOLO11s) + Ultralytics ByteTrack -> one JSON-ready frame per image.

Not the default any more (since 30 Dec 2026 the default `detection.Detector` is RF-DETR Small, see
rfdetr_detector.py). Kept for comparison. Ultralytics code and weights are AGPL-3.0: a closed product needs an
Ultralytics Enterprise licence to use this file.

Output frame (the only thing the use cases see):
    {"t": 3.2, "width": 1280, "height": 720,
     "objects": [{"id": 4, "cls": "person", "box": [x1, y1, x2, y2], "conf": 0.81}, ...]}
"""
from __future__ import annotations
from pathlib import Path
import torch
from .addons import Addons, ADDONS, AddonMissing          # noqa: F401  (re-exported for older imports)

HERE = Path(__file__).resolve().parent
# COCO class index -> name. Only these are reported (shared by every detector).
CLASSES = {0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck', 8: 'boat',
           67: 'cell phone'}
# YOLO26s (COCO-pretrained, needs ultralytics >= 8.4); yolo11s.pt is also in models/
DEFAULT_WEIGHTS = HERE / 'models' / 'yolo26s.pt'


def default_device():
    return 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'


class YoloDetector:
    """One detector per clip or camera stream: the tracker keeps ids between calls."""

    def __init__(self, weights: str | Path | None = None, imgsz: int = 960, conf: float = 0.25,
                 device: str | None = None, tracker: str | Path = HERE / 'tracker.yaml',
                 addons: list[str] | tuple = (), hivis_check: bool = True):
        from ultralytics import YOLO
        self.model = YOLO(str(weights or DEFAULT_WEIGHTS))
        self.imgsz, self.conf, self.tracker = imgsz, conf, str(tracker)
        self.device = device or default_device()
        self.addons = Addons(addons, self.device, imgsz, conf, hivis_check)

    def detect(self, image, t: float) -> dict:
        h, w = image.shape[:2]
        r = self.model.track(image, persist=True, tracker=self.tracker, imgsz=self.imgsz, conf=self.conf,
                             classes=list(CLASSES), device=self.device, verbose=False)[0]
        objects = []
        if r.boxes is not None and r.boxes.id is not None:
            for box, c, k, i in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(),
                                    r.boxes.cls.tolist(), r.boxes.id.tolist()):
                objects.append({'id': int(i), 'cls': CLASSES[int(k)],
                                'box': [round(v, 1) for v in box], 'conf': round(float(c), 3)})
        self.addons.run(image, objects)
        return {'t': round(float(t), 3), 'width': w, 'height': h, 'objects': objects}
