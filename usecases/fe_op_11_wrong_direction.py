"""FE-OP-11 Wrong direction / counterflow.

Alert when a vehicle travels against the lane's direction for at least `min_distance_m` metres.

The lane is a 4-corner zone: 1 and 2 across one end, 3 and 4 across the other. The allowed direction is set in
the settings (from end 1–2 towards end 3–4, or the reverse). Needs the camera's ground setup: the vehicle's ground
point is turned into metres and measured along the lane (from the middle of end 1–2 to the middle of end 3–4), so
the distance is the same near and far from the camera. The rule measures how far the vehicle has gone back from
the furthest point it reached in the allowed direction, so a vehicle that reverses counts too. Boxes cut by the
picture edge are ignored.
"""
from .base import UseCase, expand_classes
from .geometry import foot_point, inside, to_pixels, touches_edge, median3, check_corners

FORWARD = 'from end 1–2 to end 3–4'
BACKWARD = 'from end 3–4 to end 1–2'


class WrongDirection(UseCase):
    META = {
        'id': 'FE-OP-11',
        'name': 'Wrong direction / counterflow',
        'description': "Alert when a vehicle drives against the lane's direction.",
        'ground': 'required',
        'zones': {'required': True, 'label': 'Lane', 'corners': 4,
                  'help': 'Click 4 corners of the lane: 1 and 2 across one end, then 3 and 4 across the other end. '
                          'Set which way traffic may go below.'},
        'settings': [
            {'key': 'allowed', 'label': 'Traffic may go', 'type': 'select', 'options': [FORWARD, BACKWARD],
             'default': FORWARD},
            {'key': 'min_distance_m', 'label': 'Alert after going the wrong way for', 'type': 'number', 'unit': 'm',
             'min': 1, 'max': 50, 'step': 0.5, 'default': 5},
            {'key': 'classes', 'label': 'Vehicles', 'type': 'multiselect',
             'options': ['car', 'truck', 'bus', 'motorcycle'], 'default': ['car', 'truck', 'bus', 'motorcycle']},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.35},
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        check_corners(self.zones, self.META['id'])
        if self.settings['allowed'] not in (FORWARD, BACKWARD):
            raise ValueError(f"FE-OP-11: 'allowed' must be one of: {FORWARD}; {BACKWARD}")
        self.classes = expand_classes(self.settings['classes'])
        self.lanes = None
        self.raw = {}           # (track, lane) -> recent positions along the allowed direction (m)
        self.best = {}          # (track, lane) -> furthest position reached in the allowed direction
        self.last = {}          # (track, lane) -> time last seen in the lane
        self.alerted = set()
        self.shown = {}         # track id -> metres gone the wrong way this frame (for the inspection clip)

    def labels(self):
        return {i: f'{v:.1f} m wrong way' for i, v in self.shown.items() if v >= 0.5}

    def _lanes(self, frame, g):
        """Per lane: polygon in pixels, start point and unit direction on the ground (allowed way)."""
        out = []
        for z in self.zones:
            poly = to_pixels(z['polygon'], frame['width'], frame['height'])
            ends = [((poly[0][0] + poly[1][0]) / 2, (poly[0][1] + poly[1][1]) / 2),
                    ((poly[2][0] + poly[3][0]) / 2, (poly[2][1] + poly[3][1]) / 2)]
            a, b = g.to_ground(ends[0]), g.to_ground(ends[1])
            if a is None or b is None:
                raise ValueError(f"FE-OP-11: lane '{z['name']}' reaches above the horizon; draw it on the road")
            if self.settings['allowed'] == BACKWARD:
                a, b = b, a
            n = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 or 1.0
            out.append((z, poly, a, ((b[0] - a[0]) / n, (b[1] - a[1]) / n)))
        return out

    def update(self, frame):
        s, t, w, h = self.settings, frame['t'], frame['width'], frame['height']
        g = self.ground(frame)
        if self.lanes is None:
            self.lanes = self._lanes(frame, g)
        alerts = []
        self.shown = {}
        for o in frame['objects']:
            if o['cls'] not in self.classes or o['conf'] < s['min_conf'] or touches_edge(o['box'], w, h):
                continue
            fp = foot_point(o['box'])
            gp = g.to_ground(fp)
            if gp is None:
                continue
            for z, poly, start, d in self.lanes:
                if not inside(fp, poly):
                    continue
                key = (o['id'], z['name'])
                if key in self.last and t - self.last[key] > 2.0:    # left the lane and came back: start again
                    self.raw.pop(key, None); self.best.pop(key, None)
                self.last[key] = t
                along = (gp[0] - start[0]) * d[0] + (gp[1] - start[1]) * d[1]
                raw = self.raw.setdefault(key, [])
                raw.append(along)
                del raw[:-3]
                pos = median3(raw)
                best = self.best[key] = max(self.best.get(key, pos), pos)
                back = best - pos
                self.shown[o['id']] = back
                if key not in self.alerted and back >= s['min_distance_m']:
                    self.alerted.add(key)
                    alerts.append(self.alert(frame, 'wrong_direction',
                                             f"{o['cls'].capitalize()} going the wrong way in {z['name']} "
                                             f"({back:.0f} m)",
                                             [o], severity='critical', zone=z['name'], distance_m=round(back, 1)))
        return alerts
