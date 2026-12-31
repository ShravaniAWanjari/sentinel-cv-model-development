"""FE-SC-01 Line crossing / virtual fence.

Draw a line with 2 points. Side A is on the left when going from point 1 to point 2 (the editor and the clip show
A and B). A person or vehicle whose feet cross the line in the set direction raises an alert. The position is the
median of the last 3 frames, so a box that jumps for one frame does not cross. The same object alerts again on the
same line only after `rearm_s` seconds.
"""
from .base import UseCase, expand_classes
from .geometry import foot_point, to_pixels, side, crosses, check_line
from .motion import Trails

EITHER, A_TO_B, B_TO_A = 'either way', 'from side A to side B', 'from side B to side A'


class LineWatch:
    """Which side of each line every track was last clearly on. A step that ends on the line itself is skipped, so
    a foot point landing exactly on the line does not hide the crossing."""

    def __init__(self):
        self.last = {}      # (track id, line) -> (side, point)

    def crossings(self, tid, pt, lines):
        """Lines the track crossed since it was last clearly on a side: [(line name, 'A→B' or 'B→A')].
        lines: [(name, a, b)] in pixels."""
        out = []
        for name, a, b in lines:
            sd = side(pt, a, b)
            if sd == 0:
                continue
            key = (tid, name)
            prev = self.last.get(key)
            self.last[key] = (sd, pt)
            if prev and prev[0] != sd and crosses(prev[1], pt, a, b):
                out.append((name, 'A→B' if prev[0] > 0 else 'B→A'))
        return out

    def forget(self, alive):
        for key in [k for k in self.last if k[0] not in alive]:
            del self.last[key]


def lines_px(zones, w, h):
    return [(z['name'], *to_pixels(z['polygon'], w, h)) for z in zones]


class LineCrossing(UseCase):
    META = {
        'id': 'FE-SC-01',
        'name': 'Line crossing / virtual fence',
        'description': 'Alert when a person or vehicle crosses a drawn line in the set direction.',
        'zones': {'required': True, 'label': 'Line', 'corners': 2,
                  'help': 'Click 2 points on the ground. Side A is on the left going from point 1 to point 2.'},
        'settings': [
            {'key': 'classes', 'label': 'Who', 'type': 'multiselect', 'options': ['person', 'vehicle'],
             'default': ['person']},
            {'key': 'direction', 'label': 'Alert when crossing', 'type': 'select', 'options': [EITHER, A_TO_B, B_TO_A],
             'default': EITHER},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.4},
            {'key': 'rearm_s', 'label': 'Same object alerts again after', 'type': 'number', 'unit': 's',
             'min': 1, 'max': 600, 'step': 1, 'default': 30},
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        check_line(self.zones, self.META['id'])
        if self.settings['direction'] not in (EITHER, A_TO_B, B_TO_A):
            raise ValueError(f"FE-SC-01: 'direction' must be one of: {EITHER}; {A_TO_B}; {B_TO_A}")
        self.classes = expand_classes(self.settings['classes'])
        self.trails = Trails(keep_s=3.0)
        self.watch = LineWatch()
        self.last_alert = {}    # (track id, line) -> time

    def update(self, frame):
        s, t = self.settings, frame['t']
        want = {EITHER: {'A→B', 'B→A'}, A_TO_B: {'A→B'}, B_TO_A: {'B→A'}}[s['direction']]
        lines = lines_px(self.zones, frame['width'], frame['height'])
        alerts = []
        for o in frame['objects']:
            if o['cls'] not in self.classes or o['conf'] < s['min_conf']:
                continue
            pt = self.trails.add(o['id'], t, foot_point(o['box']))
            for name, way in self.watch.crossings(o['id'], pt, lines):
                key = (o['id'], name)
                if way not in want or t - self.last_alert.get(key, -1e9) < s['rearm_s']:
                    continue
                self.last_alert[key] = t
                alerts.append(self.alert(frame, 'line_crossing', f"{o['cls'].capitalize()} crossed {name} ({way})",
                                         [o], zone=name, direction=way))
        self.trails.prune(t)
        self.watch.forget(self.trails.pts)
        return alerts
