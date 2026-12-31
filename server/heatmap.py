"""Pictures for a workforce-activity report (FE-OP-20). Viewer only: the use case's report is plain data.

- frame: the original frame from the middle of the clip, untouched (overlays stay unobtrusive on top of it)
- occluders: the same frame with only the people and vehicles in it kept (alpha elsewhere). The view lays it over
  the corridors, so routes pass behind the workers and vehicles standing on them. Needs a segmentation model in
  detection/models (yolo11s-seg.pt); without one there is no occluder layer and routes are drawn on top.
- zones: the frame with the ranked activity zones outlined (the thumbnail in the alerts table)
"""
from pathlib import Path

import cv2
import numpy as np

SEG_MODEL = Path(__file__).resolve().parent.parent / 'detection' / 'models' / 'yolo11s-seg.pt'
OCCLUDERS = {0, 1, 2, 3, 5, 7}             # COCO: person, bicycle, car, motorcycle, bus, truck
_seg = None


def occluders(image):
    """BGRA: the people and vehicles of the frame, transparent elsewhere; None without a segmentation model."""
    global _seg
    if not SEG_MODEL.exists():
        return None
    if _seg is None:
        from ultralytics import YOLO
        _seg = YOLO(str(SEG_MODEL))
    h, w = image.shape[:2]
    res = _seg.predict(image, conf=0.35, classes=sorted(OCCLUDERS), retina_masks=True, verbose=False)[0]
    alpha = np.zeros((h, w), np.float32)
    if res.masks is not None:
        for m in res.masks.data.cpu().numpy():
            alpha = np.maximum(alpha, cv2.resize(m.astype(np.float32), (w, h)))
    alpha = cv2.GaussianBlur(cv2.erode(alpha, np.ones((3, 3), np.uint8)), (0, 0), 1.2)   # soft, tight edges
    return np.dstack([image, (alpha * 255).clip(0, 255).astype(np.uint8)])


def draw_zones(image, report):
    """The frame with the activity zones outlined and numbered by rank (the alert-table thumbnail)."""
    h, w = image.shape[:2]
    out = image.copy()
    fill = out.copy()
    for i, z in enumerate(report['data'].get('zones', [])):
        pts = np.array([[x * w, y * h] for x, y in z['polygon']], np.int32)
        cv2.fillPoly(fill, [pts], (110, 62, 30))
    out = cv2.addWeighted(fill, 0.45, out, 0.55, 0)
    for i, z in enumerate(report['data'].get('zones', [])):
        pts = np.array([[x * w, y * h] for x, y in z['polygon']], np.int32)
        cv2.polylines(out, [pts], True, (230, 220, 60) if i == 0 else (255, 255, 255), max(2, w // 400), cv2.LINE_AA)
        x, y = pts[:, 0].mean(), pts[:, 1].min()
        label = f"{z.get('id', '#' + str(i + 1))} {z['name']}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, w / 1600, 2)
        x0, y0 = int(x - tw / 2 - 8), int(max(0, y - th - 22))
        cv2.rectangle(out, (x0, y0), (x0 + tw + 16, y0 + th + 14), (39, 24, 17), -1)
        cv2.putText(out, label, (x0 + 8, y0 + th + 7), cv2.FONT_HERSHEY_SIMPLEX, w / 1600, (255, 255, 255), 2, cv2.LINE_AA)
    return out


def draw_layers(image, report):
    """-> (original frame BGR, occluders BGRA or None, thumbnail BGR), all uint8, ready to save."""
    return image, occluders(image), draw_zones(image, report)
