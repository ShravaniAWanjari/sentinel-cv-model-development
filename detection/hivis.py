"""Hi-vis colour check for vests found by the PPE add-on model.

The PPE model also calls a white shirt with a tie, or a jacket held over a tablet, a "vest" (tested 28 Dec 2026 on
a generated port clip: a man in a suit was a "vest" at 0.25–0.58 in almost every frame). A real high-visibility vest
is fluorescent yellow / lime or orange, so a "vest" box with almost none of those colours is turned into "no vest".

Measured on 5 clips (overcast, dusk, daylight, generated): real vests had 17–76 % hi-vis pixels in 95 of 100
detections (dusk down to ~5 %); the suit had 0 % every time. Not judged (label kept as the model gave it):
- dark scenes (median brightness of the whole frame under DARK_V): at night a vest's colour fades and only its
  reflective stripes show;
- boxes smaller than MIN_PX on a side (too few pixels).
"""
from __future__ import annotations
import cv2
import numpy as np

MIN_SHARE = 0.04      # a "vest" with less hi-vis colour than this is not a hi-vis vest
DARK_V = 60           # frame median brightness (0-255) below which colour is not judged
MIN_PX = 10


def scene_is_dark(image) -> bool:
    small = cv2.resize(image, (160, 90), interpolation=cv2.INTER_AREA)
    return float(np.median(cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[..., 2])) < DARK_V


def hivis_share(image, box) -> float | None:
    """Share of fluorescent yellow / lime / orange pixels in the middle of the box (None = too small)."""
    x1, y1, x2, y2 = (int(round(v)) for v in box)
    h, w = image.shape[:2]
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    bw, bh = x2 - x1, y2 - y1
    if bw < MIN_PX or bh < MIN_PX:
        return None
    roi = image[y1 + bh // 8:y2 - bh // 8, x1 + bw // 6:x2 - bw // 6]     # leave out arms and background
    if roi.size == 0:
        return None
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]                        # OpenCV hue is 0-180
    yellow = (H >= 22) & (H <= 50) & (S >= 70) & (V >= 80)               # yellow and lime, pale in overcast light
    orange = (H >= 2) & (H <= 21) & (S >= 110) & (V >= 80)
    return float((yellow | orange).mean())


def check_vests(image, objects) -> None:
    """Turn "vest" objects without hi-vis colour into "no vest" (in place). Adds 'hivis' (share) to each judged vest."""
    if scene_is_dark(image):
        return
    for o in objects:
        if o['cls'] != 'vest':
            continue
        share = hivis_share(image, o['box'])
        if share is None:
            continue
        o['hivis'] = round(share, 2)
        if share < MIN_SHARE:
            o['cls'] = 'no vest'
