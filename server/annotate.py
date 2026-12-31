"""Drawing for inspection: every analysed frame with all detected boxes, zones and the alert, written to an
H.264 MP4 that plays in any browser. Viewer concern only: detection/ and usecases/ do not depend on it."""
from __future__ import annotations
import cv2
import numpy as np
import imageio_ffmpeg

VEHICLES = {'car', 'motorcycle', 'bus', 'truck'}
COL = {'person': (0, 200, 255), 'vehicle': (255, 170, 0), 'other': (200, 120, 255),
       'low': (150, 150, 150), 'zone': (40, 40, 230), 'alert': (0, 0, 255)}
MAX_W = 1280


def _colour(cls):
    return COL['person'] if cls == 'person' else COL['vehicle'] if cls in VEHICLES else COL['other']


def _label(img, text, x, y, colour, scale=0.5):
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    y = max(th + 4, y)
    cv2.rectangle(img, (x, y - th - 4), (x + tw + 4, y + 1), colour, -1)
    cv2.putText(img, text, (x + 2, y - 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 1, cv2.LINE_AA)


def _dashed_rect(img, p1, p2, colour):
    (x1, y1), (x2, y2) = p1, p2
    for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        n = max(1, int(np.hypot(b[0] - a[0], b[1] - a[1]) // 8))
        for i in range(0, n, 2):
            s = (int(a[0] + (b[0] - a[0]) * i / n), int(a[1] + (b[1] - a[1]) * i / n))
            e = (int(a[0] + (b[0] - a[0]) * (i + 1) / n), int(a[1] + (b[1] - a[1]) * (i + 1) / n))
            cv2.line(img, s, e, colour, 1)


def draw_zones(img, zones, numbered=False):
    h, w = img.shape[:2]
    if not zones:
        return img
    overlay = img.copy()
    for z in zones:
        pts = np.array([(int(x * w), int(y * h)) for x, y in z['polygon']])
        cv2.fillPoly(overlay, [pts], COL['zone'])
    img = cv2.addWeighted(overlay, 0.16, img, 0.84, 0)
    for z in zones:
        pts = np.array([(int(x * w), int(y * h)) for x, y in z['polygon']])
        cv2.polylines(img, [pts], True, COL['zone'], 2)
        _label(img, z['name'], int(pts[0][0]) + 2, int(pts[0][1]) - 2, (120, 120, 255))
        if numbered:                                   # 4-corner zones: show which end is which
            for i, (x, y) in enumerate(pts):
                cv2.circle(img, (int(x), int(y)), 11, COL['zone'], -1)
                cv2.putText(img, str(i + 1), (int(x) - 5, int(y) + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        if len(pts) == 2:                              # a line: side A is on the left going from point 1 to 2
            (x1, y1), (x2, y2) = pts
            n = max(1.0, float(np.hypot(x2 - x1, y2 - y1)))
            mx, my, nx, ny = (x1 + x2) / 2, (y1 + y2) / 2, (y2 - y1) / n * 24, -(x2 - x1) / n * 24
            for t, sx, sy in (('A', mx + nx, my + ny), ('B', mx - nx, my - ny)):
                cv2.circle(img, (int(sx), int(sy)), 11, (40, 40, 40), -1)
                cv2.putText(img, t, (int(sx) - 6, int(sy) + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def draw_frame(image, frame, zones, min_conf=0.0, usecase='', alert=None, numbered=False, labels=None):
    """All objects of one frame. Objects below the rule's confidence are thin, dashed and grey.
    alert: one alert or a list of alerts shown on this frame (their objects in red, their messages in the banner)."""
    img = draw_zones(image.copy(), zones, numbered)
    alerts = alert if isinstance(alert, list) else [alert] if alert else []
    hot = {o['id'] for a in alerts for o in a.get('objects', [])
           if o['id'] >= 0 or a['t'] == frame['t']}      # add-on ids (negative) only mean something in their own frame
    counts = {}
    for o in frame['objects']:
        x1, y1, x2, y2 = map(int, o['box'])
        counts[o['cls']] = counts.get(o['cls'], 0) + 1
        if o['id'] in hot:
            cv2.rectangle(img, (x1, y1), (x2, y2), COL['alert'], 4)
            _label(img, f"ALERT {o['cls']} #{o['id']} {o['conf']:.2f}", x1, y1 - 3, (80, 80, 255), 0.55)
            if labels and o['id'] in labels:
                _label(img, labels[o['id']], x1 + 3, y2 - 6, (80, 80, 255), 0.6)
        elif o['conf'] < min_conf:
            _dashed_rect(img, (x1, y1), (x2, y2), COL['low'])
            _label(img, f"{o['cls']} {o['conf']:.2f} (ignored)", x1, y1 - 3, COL['low'], 0.4)
        else:
            c = _colour(o['cls'])
            cv2.rectangle(img, (x1, y1), (x2, y2), c, 2)
            _label(img, f"{o['cls']} #{o['id']} {o['conf']:.2f}", x1, y1 - 3, c)
            if labels and o['id'] in labels:              # what the rule measured, e.g. speed
                _label(img, labels[o['id']], x1 + 3, y2 - 6, c, 0.6)
    seen = ', '.join(f'{n} {k}' for k, n in sorted(counts.items())) or 'nothing detected'
    bar = f"{usecase}  t={frame['t']:.2f}s  {seen}"
    cv2.rectangle(img, (0, 0), (img.shape[1], 30), (0, 0, 0), -1)
    cv2.putText(img, bar, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    if alerts:
        msg = 'ALERT  ' + '  ·  '.join(dict.fromkeys(a['message'] for a in reversed(alerts)))
        cv2.rectangle(img, (0, img.shape[0] - 38), (img.shape[1], img.shape[0]), (0, 0, 200), -1)
        cv2.putText(img, msg, (10, img.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    return img


class ClipWriter:
    """H.264 MP4 at the analysis rate: one video frame per analysed frame, exactly what the model saw."""

    def __init__(self, path, fps):
        self.path, self.fps, self.gen, self.size = str(path), fps, None, None

    def _fit(self, img):
        h, w = img.shape[:2]
        if self.size is None:
            s = min(1.0, MAX_W / w)
            self.size = (int(w * s) // 2 * 2, int(h * s) // 2 * 2)      # H.264 needs even sizes
            self.gen = imageio_ffmpeg.write_frames(self.path, self.size, fps=self.fps, codec='libx264',
                                                   pix_fmt_out='yuv420p', quality=7, macro_block_size=2,
                                                   output_params=['-movflags', '+faststart'])
            self.gen.send(None)
        if (w, h) != self.size:
            img = cv2.resize(img, self.size, interpolation=cv2.INTER_AREA)
        return img

    def write(self, img, repeat=1):
        img = cv2.cvtColor(self._fit(img), cv2.COLOR_BGR2RGB)
        for _ in range(repeat):
            self.gen.send(img)

    def close(self):
        if self.gen is not None:
            self.gen.close()
