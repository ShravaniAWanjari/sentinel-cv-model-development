"""'Find people in this clip' for the ground setup: upright people become height measurements (~1.7 m each).

Uses detections already saved by an earlier run of the clip when there are some, otherwise detects on a dozen
frames spread over the clip. Only clear, upright, uncut people are kept, spread from near to far.
"""
from __future__ import annotations
import json
from pathlib import Path
from detection import Detector, frames, info

FRAMES = Path(__file__).resolve().parent.parent / 'data' / 'frames'


def _upright(o, w, h):
    x1, y1, x2, y2 = o['box']
    bw, bh = x2 - x1, y2 - y1
    edge = 0.015
    return (o['cls'] == 'person' and o['conf'] >= 0.6 and bh >= 0.05 * h and 1.9 <= bh / max(bw, 1) <= 4.5
            and x1 > edge * w and x2 < (1 - edge) * w and y1 > edge * h and y2 < (1 - edge) * h)


def find_people(clip, runs, limit=12):
    rows = []
    for r in sorted(runs, key=lambda r: -r['created']):          # reuse saved detections of this clip
        p = FRAMES / f"{r['id']}.jsonl"
        if r.get('clip_id') == clip['id'] and p.exists():
            rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
            break
    if not rows:
        fps = max(0.5, min(5.0, 12.0 / max(info(clip['path'])['seconds'], 1.0)))
        det = Detector()
        rows = [det.detect(img, t) for t, img in frames(clip['path'], fps)]
    picked, seen = [], {}
    for f in rows:
        w, h = f['width'], f['height']
        for o in f['objects']:
            if not _upright(o, w, h):
                continue
            # one per person track every 2 s, so a person standing still is not counted ten times
            if o['id'] in seen and f['t'] - seen[o['id']] < 2.0:
                continue
            seen[o['id']] = f['t']
            x1, y1, x2, y2 = o['box']
            cx = (x1 + x2) / 2
            picked.append({'kind': 'height', 'a': [round(cx / w, 4), round(y2 / h, 4)],
                           'b': [round(cx / w, 4), round(y1 / h, 4)], 'metres': 1.7, 'label': 'Person (found)',
                           'weight': 0.5, 'auto': True, 't': f['t']})
    if len(picked) > limit:                                      # keep a spread from near to far
        picked.sort(key=lambda m: m['a'][1])
        step = (len(picked) - 1) / (limit - 1)
        picked = [picked[round(i * step)] for i in range(limit)]
    return picked
