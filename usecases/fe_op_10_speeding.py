"""FE-OP-10 Vehicle speeding.

Alert when a vehicle drives faster than `limit_kmh` inside a zone for at least `hold_s` seconds.

Needs the camera's ground setup (usecases/ground.py): the vehicle's ground point (bottom centre of its box) is
turned into metres on the ground, and its speed is the distance covered over the last `window_s` seconds. The zone
can be any shape; draw it on the road surface. Boxes cut by the picture edge are ignored (their ground point is
wrong), and the position is the median of the last 3 frames so one bad box does not make a speed.
"""
from .base import UseCase, expand_classes
from .geometry import foot_point, inside, to_pixels, touches_edge, median3


class Speeding(UseCase):
    META = {
        'id': 'FE-OP-10',
        'name': 'Vehicle speeding',
        'description': 'Alert when a vehicle drives faster than the speed limit.',
        'ground': 'required',
        'zones': {'required': True, 'label': 'Speed zone',
                  'help': 'Draw the stretch of road where the limit applies, on the road surface.'},
        'settings': [
            {'key': 'limit_kmh', 'label': 'Speed limit', 'type': 'number', 'unit': 'km/h',
             'min': 1, 'max': 120, 'step': 1, 'default': 20},
            {'key': 'hold_s', 'label': 'Over the limit for at least', 'type': 'number', 'unit': 's',
             'min': 0, 'max': 10, 'step': 0.2, 'default': 0.6},
            {'key': 'window_s', 'label': 'Measure speed over', 'type': 'number', 'unit': 's',
             'min': 0.4, 'max': 3, 'step': 0.2, 'default': 1.0,
             'help': 'Longer is steadier but reacts later.'},
            {'key': 'classes', 'label': 'Vehicles', 'type': 'multiselect',
             'options': ['car', 'truck', 'bus', 'motorcycle'], 'default': ['car', 'truck', 'bus', 'motorcycle']},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.35},
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.classes = expand_classes(self.settings['classes'])
        self.raw = {}           # (track, zone) -> last 3 [(t, x, z)] ground points, for smoothing
        self.trail = {}         # (track, zone) -> [(t, x, z)] smoothed, last window_s seconds
        self.over_since = {}    # (track, zone) -> time first over the limit
        self.alerted = set()
        self.prev_t, self.step = None, 0.0
        self.shown = {}         # track id -> measured km/h this frame (for the inspection clip)

    def labels(self):
        return {i: f'{v:.0f} km/h' for i, v in self.shown.items()}

    def update(self, frame):
        s, t, w, h = self.settings, frame['t'], frame['width'], frame['height']
        g = self.ground(frame)
        if self.prev_t is not None and t > self.prev_t:
            self.step = t - self.prev_t
        self.prev_t = t
        alerts, seen = [], set()
        self.shown = {}
        for o in frame['objects']:
            if o['cls'] not in self.classes or o['conf'] < s['min_conf'] or touches_edge(o['box'], w, h):
                continue
            fp = foot_point(o['box'])
            gp = g.to_ground(fp)
            if gp is None:
                continue
            for z in self.zones:
                if not inside(fp, to_pixels(z['polygon'], w, h)):
                    continue
                key = (o['id'], z['name'])
                seen.add(key)
                raw = self.raw.setdefault(key, [])
                raw.append((t,) + gp)
                del raw[:-3]
                if len(raw) < 3:
                    continue
                # median of the last 3 positions, dated at the middle frame: one bad box does not move it
                tm, x, y = raw[1][0], median3([p[1] for p in raw]), median3([p[2] for p in raw])
                tr = self.trail.setdefault(key, [])
                tr.append((tm, x, y))
                while tm - tr[0][0] > s['window_s'] + 1e-6:
                    tr.pop(0)
                t0, x0, y0 = tr[0]
                if tm - t0 < 0.6 * s['window_s']:
                    continue                                    # not enough track yet
                kmh = ((x - x0) ** 2 + (y - y0) ** 2) ** 0.5 / (tm - t0) * 3.6
                self.shown[o['id']] = kmh
                if kmh <= s['limit_kmh']:
                    self.over_since.pop(key, None)
                    continue
                self.over_since.setdefault(key, t)
                over_s = t - self.over_since[key] + self.step   # each frame counts for the time it stands for
                if key not in self.alerted and over_s >= s['hold_s'] - 0.01:
                    self.alerted.add(key)
                    sev = 'critical' if kmh >= 1.5 * s['limit_kmh'] else 'warning'
                    alerts.append(self.alert(frame, 'speeding',
                                             f"{o['cls'].capitalize()} at {kmh:.0f} km/h in {z['name']} "
                                             f"(limit {s['limit_kmh']:g})",
                                             [o], severity=sev, zone=z['name'], speed_kmh=round(kmh, 1),
                                             limit_kmh=s['limit_kmh']))
        # a vehicle that leaves the zone starts again when it comes back
        for key in [k for k in self.trail if k not in seen]:
            if t - self.trail[key][-1][0] > max(1.0, 2 * self.step):
                self.trail.pop(key); self.raw.pop(key, None); self.over_since.pop(key, None)
        return alerts
