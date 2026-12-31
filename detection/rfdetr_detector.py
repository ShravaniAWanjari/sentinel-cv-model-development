"""Default detector: RF-DETR Small (Roboflow, Apache 2.0, COCO-pretrained) + ByteTrack from Roboflow `trackers`
(Apache 2.0). Neither uses Ultralytics code, so a closed product can ship them. Add-on models (fire, PPE) are still
Ultralytics YOLOv8 weights (AGPL) until they are retrained.

    from detection import Detector          # = RFDetrDetector
    det = Detector(addons=['ppe'])          # 'small' by default; 'nano', 'medium', 'large' are also Apache 2.0
    frame = det.detect(image_bgr, t)        # same frame JSON as before

Tracker settings mirror the old tracker.yaml: boxes from 0.3 confidence match first (lower ones only extend
existing tracks), a new track needs 0.4 and two frames in a row, a lost track is kept for 3 s, boxes match at
IoU 0.2 or more. Lost time is counted in seconds from the frame times, so it is the same at 3, 5 or 8 fps.
Weights download on first use to ~/.roboflow/models (rf-detr-<size>.pth).
"""
from __future__ import annotations
import cv2
import numpy as np
from .addons import Addons
from .detector import CLASSES, default_device

NAME_TO_ID = {name: i for i, name in CLASSES.items()}       # our class ids follow the COCO-80 indices
TRACKER = dict(high_conf_det_threshold=0.3, track_activation_threshold=0.4, minimum_consecutive_frames=2,
               lost_track_buffer=90,                        # in 30-fps frames: 3 s
               minimum_iou_threshold=0.2)


class RFDetrDetector:
    SIZES = ('nano', 'small', 'medium', 'large')             # the Apache 2.0 sizes

    def __init__(self, size: str = 'small', conf: float = 0.25, device: str | None = None,
                 addons: list[str] | tuple = (), hivis_check: bool = True, imgsz: int = 960, fps: float = 5.0,
                 input_px: int | None = None):
        import rfdetr
        from rfdetr.assets.coco_classes import COCO_CLASSES
        from trackers import ByteTrackTracker
        if size not in self.SIZES:
            raise ValueError(f'RF-DETR size must be one of {self.SIZES}')
        self.model = getattr(rfdetr, 'RFDETR' + size.capitalize())()
        # RF-DETR class id (COCO category id) -> our class index, only for the classes we report
        self.keep = {cid: NAME_TO_ID[n] for cid, n in COCO_CLASSES.items() if n in NAME_TO_ID}
        self.conf = conf
        # RF-DETR input size in px (multiple of 32); None = the model's own (512 for Small)
        self.shape = {'shape': (input_px, input_px)} if input_px else {}
        self.device = device or default_device()
        self.tracker = ByteTrackTracker(frame_rate=fps, **TRACKER)
        self.addons = Addons(addons, self.device, imgsz, conf, hivis_check)   # imgsz is for the add-ons only

    def detect(self, image, t: float) -> dict:
        h, w = image.shape[:2]
        d = self.model.predict(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), threshold=self.conf,
                               include_source_image=False, **self.shape)
        d = d[[int(k) in self.keep for k in d.class_id]] if len(d) else d
        if len(d):
            d.class_id = np.array([self.keep[int(k)] for k in d.class_id])
        d = self.tracker.update(d, timestamp=float(t))
        objects = [{'id': int(i) + 1, 'cls': CLASSES[int(k)], 'box': [round(float(v), 1) for v in box],
                    'conf': round(float(c), 3)}
                   for box, c, k, i in zip(d.xyxy.tolist(), d.confidence.tolist(), d.class_id.tolist(),
                                           d.tracker_id.tolist()) if i >= 0]
        # ids start at 1 as before (the tracker counts from 0)
        self.addons.run(image, objects)
        return {'t': round(float(t), 3), 'width': w, 'height': h, 'objects': objects}
