"""FE-OP-09 Pedestrian-vehicle / equipment proximity (man-machine).

Alert when a person is closer than `distance_m` to a moving vehicle for at least `hold_s` seconds.

Distance: when the camera has a ground setup (usecases/ground.py), the ground distance in metres from the person's
feet to the near edge of the vehicle (the bottom edge of its box, on the ground). Without one, an estimate: the
pixel gap between the feet and the lower part of the vehicle box, turned into metres with the person's own height
(about `person_height_m`), with up-down gaps (depth) stretched by `depth_weight`.
"""
import math
from .base import UseCase, VEHICLES
from .geometry import foot_point, inside, to_pixels, gap_xy, bottom_band, height, centre


class Proximity(UseCase):
    META = {
        'id': 'FE-OP-09',
        'name': 'Pedestrian–vehicle / equipment proximity (man–machine)',
        'description': 'Alert when a person is too close to a moving vehicle.',
        'ground': 'optional',
        'zones': {'required': False, 'label': 'Watch area',
                  'help': 'Optional. When drawn, only people inside it count. Leave empty for the whole picture.'},
        'settings': [
            {'key': 'distance_m', 'label': 'Closer than', 'type': 'number', 'unit': 'm',
             'min': 0.5, 'max': 20, 'step': 0.5, 'default': 3.0},
            {'key': 'hold_s', 'label': 'For at least', 'type': 'number', 'unit': 's',
             'min': 0, 'max': 10, 'step': 0.2, 'default': 0.4},
            {'key': 'moving_only', 'label': 'Only moving vehicles', 'type': 'bool', 'default': True},
            {'key': 'min_speed', 'label': 'Moving means faster than', 'type': 'number', 'unit': 'vehicle lengths/s',
             'min': 0.02, 'max': 2, 'step': 0.02, 'default': 0.1,
             'help': 'Measured in the vehicle box height per second, so it works at any distance from the camera.'},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.35},
            {'key': 'depth_weight', 'label': 'Depth weight', 'type': 'number', 'min': 1, 'max': 6, 'step': 0.5,
             'default': 2.5,
             'help': 'Only used when the camera has no ground setup. Gaps up or down the picture are gaps in depth '
                     'and cover more ground than the same gap sideways. Raise for cameras looking almost straight '
                     'along the ground, lower for cameras looking down.'},
            {'key': 'person_height_m', 'label': 'Person height used for scale', 'type': 'number', 'unit': 'm',
             'min': 1.4, 'max': 2.0, 'step': 0.05, 'default': 1.7,
             'help': 'Only used when the camera has no ground setup.'},
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.trail = {}         # vehicle id -> [(t, cx, cy, box height)]
        self.close_since = {}   # (person id, vehicle id) -> time first too close
        self.alerted = set()

    def _speed(self, vid):
        """Vehicle speed in box heights per second over the last second."""
        tr = self.trail.get(vid, [])
        if len(tr) < 2:
            return 0.0
        t0, x0, y0, _ = tr[0]
        t1, x1, y1, hh = tr[-1]
        if t1 - t0 < 0.2 or hh <= 0:
            return 0.0
        return ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / hh / (t1 - t0)

    def update(self, frame):
        s = self.settings
        t, w, h = frame['t'], frame['width'], frame['height']
        objs = [o for o in frame['objects'] if o['conf'] >= s['min_conf']]
        people = [o for o in objs if o['cls'] == 'person']
        vehicles = [o for o in objs if o['cls'] in VEHICLES]
        for v in vehicles:
            cx, cy = centre(v['box'])
            tr = self.trail.setdefault(v['id'], [])
            tr.append((t, cx, cy, height(v['box'])))
            while tr and t - tr[0][0] > 1.0:
                tr.pop(0)
        if self.zones:
            polys = [to_pixels(z['polygon'], w, h) for z in self.zones]
            people = [p for p in people if any(inside(foot_point(p['box']), poly) for poly in polys)]
        alerts, seen = [], set()
        g = self.ground(frame)
        for p in people:
            ph = height(p['box'])
            if ph < 8:
                continue
            m_per_px = s['person_height_m'] / ph
            pg = g.to_ground(foot_point(p['box'])) if g else None
            for v in vehicles:
                speed = self._speed(v['id'])
                if s['moving_only'] and speed < s['min_speed']:
                    continue
                gap_m = _ground_gap(g, pg, v['box']) if pg else None
                if gap_m is None:
                    dx, dy = gap_xy(foot_point(p['box']), bottom_band(v['box']))
                    gap_m = ((dx ** 2 + (dy * s['depth_weight']) ** 2) ** 0.5) * m_per_px
                key = (p['id'], v['id'])
                if gap_m > s['distance_m']:
                    continue
                seen.add(key)
                self.close_since.setdefault(key, t)
                if key not in self.alerted and t - self.close_since[key] >= s['hold_s']:
                    self.alerted.add(key)
                    sev = 'critical' if gap_m <= s['distance_m'] / 2 else 'warning'
                    alerts.append(self.alert(frame, 'proximity',
                                             f"Person about {gap_m:.1f} m from a moving {v['cls']}",
                                             [p, v], severity=sev, distance_m=round(gap_m, 2),
                                             vehicle_speed=round(speed, 2)))
        for key in list(self.close_since):
            if key not in seen:
                self.close_since.pop(key)
        return alerts


def _ground_gap(g, pg, box):
    """Metres from a person's ground point to the near edge of a vehicle (its box's bottom edge on the ground)."""
    a, b = g.to_ground((box[0], box[3])), g.to_ground((box[2], box[3]))
    if a is None or b is None:
        return None
    ex, ez = b[0] - a[0], b[1] - a[1]
    n = ex * ex + ez * ez
    k = 0.0 if n == 0 else max(0.0, min(1.0, ((pg[0] - a[0]) * ex + (pg[1] - a[1]) * ez) / n))
    return math.hypot(pg[0] - (a[0] + k * ex), pg[1] - (a[1] + k * ez))
