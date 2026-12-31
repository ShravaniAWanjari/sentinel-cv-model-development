"""Read a video at a chosen analysis rate (3, 5 or 8 frames a second)."""
from __future__ import annotations
import cv2


def frames(path, fps: float):
    """Yield (seconds, BGR image) at about `fps` frames a second."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise FileNotFoundError(path)
    src = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step, next_t, i = 1.0 / fps, 0.0, 0
    try:
        while True:
            ok, image = cap.read()
            if not ok:
                break
            t = i / src
            if t + 1e-6 >= next_t:
                yield t, image
                next_t += step
            i += 1
    finally:
        cap.release()


def frame_at(path, t: float):
    """The image at `t` seconds (for snapshots and zone drawing)."""
    cap = cv2.VideoCapture(str(path))
    src = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * src)))
    ok, image = cap.read()
    cap.release()
    if not ok:
        raise ValueError(f'no frame at {t}s in {path}')
    return image


def info(path) -> dict:
    cap = cv2.VideoCapture(str(path))
    d = {'fps': cap.get(cv2.CAP_PROP_FPS), 'frames': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
         'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), 'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}
    cap.release()
    d['seconds'] = round(d['frames'] / d['fps'], 2) if d['fps'] else 0.0
    return d
