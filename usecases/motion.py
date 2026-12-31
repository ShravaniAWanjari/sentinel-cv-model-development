"""Per-track movement history shared by rules: is it walking, did it stand still, where is it now.

Standard library only. Positions are foot points in pixels (or anything 2-D); each track keeps the last
`keep_s` seconds. Smoothing: the current position is the median of the last 3 samples, so one bad box does not
count as a move. The history starts at a track's third sample (the first full median): a median of fewer than 3
repeats a point and made a moving car look still for 0.6–1 s (tested 28 Dec 2026 on the Parking lot clip).
During those first two samples `add` returns the point as seen, so a line crossing is still caught.
"""
from __future__ import annotations
import math
from .geometry import median3


class Trails:
    def __init__(self, keep_s=15.0):
        self.keep_s = keep_s
        self.raw = {}       # track id -> [(t, x, y)] as seen
        self.pts = {}       # track id -> [(t, x, y)] smoothed

    def add(self, tid, t, pt):
        raw = self.raw.setdefault(tid, [])
        raw.append((t, pt[0], pt[1]))
        del raw[:-3]
        if len(raw) < 3:
            return pt
        p = (t, median3([r[1] for r in raw]), median3([r[2] for r in raw]))
        trail = self.pts.setdefault(tid, [])
        trail.append(p)
        while trail and t - trail[0][0] > self.keep_s:
            trail.pop(0)
        return p[1:]

    def last(self, tid):
        tr = self.pts.get(tid)
        return tr[-1][1:] if tr else None

    def previous(self, tid):
        """The smoothed position one sample before the latest (for crossing tests)."""
        tr = self.pts.get(tid)
        return tr[-2][1:] if tr and len(tr) >= 2 else None

    def moved(self, tid, over_s):
        """Distance between now and `over_s` seconds ago (None until the track is that old)."""
        tr = self.pts.get(tid)
        if not tr or tr[-1][0] - tr[0][0] < over_s - 1e-6:
            return None
        t = tr[-1][0]
        old = next(p for p in reversed(tr) if t - p[0] >= over_s - 1e-6)
        return math.hypot(tr[-1][1] - old[1], tr[-1][2] - old[2])

    def longest_still(self, tid, since, radius, step=0.0):
        """Longest time (s) after `since` the track stayed within `radius` of one spot. `radius` is a number or a
        function (point -> radius), e.g. a quarter of the box width or a metre on the ground. Each sample counts
        for the time it stands for (`step`)."""
        tr = [p for p in self.pts.get(tid, []) if p[0] >= since - 1e-6]
        best, start = 0.0, 0
        for i, p in enumerate(tr):
            r = radius(p[1:]) if callable(radius) else radius
            while start < i and math.hypot(p[1] - tr[start][1], p[2] - tr[start][2]) > r:
                start += 1
            best = max(best, p[0] - tr[start][0] + step)
        return best

    def forget(self, tid):
        self.raw.pop(tid, None)
        self.pts.pop(tid, None)

    def prune(self, now, after_s=5.0):
        """Drop tracks not seen for `after_s` seconds."""
        for tid in [k for k, v in self.pts.items() if v and now - v[-1][0] > after_s]:
            self.forget(tid)


class Evidence:
    """Per key (e.g. track id): was the sign seen in each recent frame. `ratio(key)` = share of frames over the
    last `window_s` seconds with the sign; `frames(key)` = how many frames had it; `full(key)` = the key has been
    watched for the whole window (so a decision never rests on the first couple of frames)."""

    def __init__(self, window_s):
        self.window_s = window_s
        self.seen = {}      # key -> [(t, bool)]
        self.step = None    # time between analysed frames

    def add(self, key, t, yes):
        h = self.seen.setdefault(key, [])
        if h and t > h[-1][0]:
            self.step = t - h[-1][0] if self.step is None else min(self.step, t - h[-1][0])
        h.append((t, bool(yes)))
        while h and t - h[0][0] > self.window_s - 1e-6:
            h.pop(0)

    def full(self, key):
        """True once the samples kept span the window (each sample counts for one frame's time)."""
        h = self.seen.get(key, [])
        return bool(h) and self.step is not None and h[-1][0] - h[0][0] + self.step >= self.window_s - 0.01

    def frames(self, key):
        return sum(1 for _, y in self.seen.get(key, []) if y)

    def ratio(self, key):
        h = self.seen.get(key, [])
        return self.frames(key) / len(h) if h else 0.0

    def prune(self, now, after_s=5.0):
        for k in [k for k, h in self.seen.items() if h and now - h[-1][0] > after_s]:
            del self.seen[k]
