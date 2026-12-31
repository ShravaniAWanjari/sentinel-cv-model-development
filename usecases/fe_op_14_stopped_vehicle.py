"""FE-OP-14 Unauthorised / illegal parking, stopped vehicle.

Alert when a vehicle stands still inside a no-parking / no-stopping zone for at least `stopped_s` seconds.

Standing still: the vehicle's ground point (bottom centre of its box, median of the last 3 frames so one bad box
does not count as a move) stays within a small circle around where it stopped. The circle is `still_m` metres
when the camera has a ground setup, otherwise a quarter of the vehicle's box width (about a metre for a car seen
side on). Moving out of the circle starts the time again from the new spot.

Parked vehicles often lose their track id (someone walks past, the detector misses a frame or two). So a spot
where a vehicle stood still for 2 s or more is remembered for `forget_s` seconds after its vehicle disappears, and a vehicle that turns up on the same spot
(boxes overlap by half or more) carries on with the time already counted, instead of starting again from zero.
One alert per stopped spot.
"""
from .base import UseCase, expand_classes
from .geometry import foot_point, inside, to_pixels, median3


def overlap(a, b):
    """Intersection over union of two boxes."""
    iw = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = iw * ih
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class StoppedVehicle(UseCase):
    META = {
        'id': 'FE-OP-14',
        'name': 'Unauthorised parking / stopped vehicle',
        'description': 'Alert when a vehicle stops in a no-parking or no-stopping zone for too long.',
        'ground': 'optional',
        'zones': {'required': True, 'label': 'No-parking zone',
                  'help': 'Draw the ground area where vehicles may not stop. The bottom of the vehicle decides '
                          'in or out.'},
        'settings': [
            {'key': 'stopped_s', 'label': 'Stopped for at least', 'type': 'number', 'unit': 's',
             'min': 1, 'max': 3600, 'step': 1, 'default': 30},
            {'key': 'classes', 'label': 'Vehicles', 'type': 'multiselect',
             'options': ['car', 'truck', 'bus', 'motorcycle'], 'default': ['car', 'truck', 'bus', 'motorcycle']},
            {'key': 'still_m', 'label': 'Counts as still within', 'type': 'number', 'unit': 'm',
             'min': 0.2, 'max': 5, 'step': 0.1, 'default': 1.0,
             'help': 'Used when the camera has a ground setup. Without one: a quarter of the vehicle\'s width.'},
            {'key': 'forget_s', 'label': 'Remember a stopped spot for', 'type': 'number', 'unit': 's',
             'min': 0, 'max': 120, 'step': 1, 'default': 10,
             'help': 'If the vehicle is lost and found again on the same spot within this time, its time carries on.'},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.35},
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.classes = expand_classes(self.settings['classes'])
        self.raw = {}       # track id -> last 3 foot points (pixels)
        self.spots = {}     # track id -> {'zone', 'anchor' (pixels), 'since', 'box', 'seen', 'alerted'}
        self.lost = []      # spots whose vehicle disappeared: same dicts, kept for forget_s seconds
        self.prev_t, self.step = None, 0.0
        self.shown = {}

    def labels(self):
        return self.shown

    def _still(self, g, a, b, box):
        """True when foot points a and b are close enough to count as the same parking spot."""
        if g is not None:
            ga, gb = g.to_ground(a), g.to_ground(b)
            if ga is not None and gb is not None:
                return ((ga[0] - gb[0]) ** 2 + (ga[1] - gb[1]) ** 2) ** 0.5 <= self.settings['still_m']
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 <= 0.25 * (box[2] - box[0])

    def update(self, frame):
        s, t, w, h = self.settings, frame['t'], frame['width'], frame['height']
        g = self.ground(frame)
        if self.prev_t is not None and t > self.prev_t:
            self.step = t - self.prev_t
        self.prev_t = t
        alerts, seen, self.shown = [], set(), {}
        polys = [(z['name'], to_pixels(z['polygon'], w, h)) for z in self.zones]
        for o in frame['objects']:
            if o['cls'] not in self.classes or o['conf'] < s['min_conf']:
                continue
            raw = self.raw.setdefault(o['id'], [])
            raw.append(foot_point(o['box']))
            del raw[:-3]
            fp = (median3([p[0] for p in raw]), median3([p[1] for p in raw]))
            zone = next((name for name, poly in polys if inside(fp, poly)), None)
            sp = self.spots.get(o['id'])
            if zone is None:
                self.spots.pop(o['id'], None)
                continue
            seen.add(o['id'])
            if sp and (sp['zone'] != zone or not self._still(g, sp['anchor'], fp, o['box'])):
                sp = None                                       # it moved: the time starts again here
            if sp is None:
                # a vehicle found again on a spot whose vehicle was lost carries on with that spot's time
                old = max((x for x in self.lost if x['zone'] == zone and overlap(x['box'], o['box']) >= 0.5),
                          key=lambda x: overlap(x['box'], o['box']), default=None)
                if old:
                    self.lost.remove(old)
                    sp = dict(old, anchor=fp)
                else:
                    sp = {'zone': zone, 'anchor': fp, 'since': t, 'alerted': False}
            sp.update(box=o['box'], seen=t)
            self.spots[o['id']] = sp
            stopped = t - sp['since'] + self.step               # each frame counts for the time it stands for
            if stopped >= 2:
                self.shown[o['id']] = f'stopped {stopped:.0f} s'
            if not sp['alerted'] and stopped >= s['stopped_s'] - 0.01:
                sp['alerted'] = True
                alerts.append(self.alert(frame, 'stopped_vehicle',
                                         f"{o['cls'].capitalize()} stopped in {zone} for {stopped:.0f} s",
                                         [o], zone=zone, stopped_s=round(stopped, 1)))
        # vehicles not seen this frame: keep their spot for a while in case they are found again
        # (only spots where a vehicle really stood still: one that was driving past leaves nothing behind)
        for tid in [i for i in self.spots if i not in seen]:
            sp = self.spots.pop(tid)
            if sp['seen'] - sp['since'] >= 2.0:
                self.lost.append(sp)
        self.lost = [x for x in self.lost if t - x['seen'] <= s['forget_s']]
        return alerts
