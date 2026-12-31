"""Person check family: something about each tracked person (a phone in the hand, a helmet missing) seen in
enough of the recent frames raises one alert per person. Used by FE-PS-10 phone use and FE-PS-01 PPE.

A use case says, per person and frame, whether the sign is there (`sign(person, others)` -> (yes, detail) or
None = can't tell this frame). Optional zones: only people whose feet are inside one are checked. Standard library
only.
"""
from .base import UseCase
from .geometry import foot_point, inside, to_pixels, height, touches_edge
from .motion import Evidence

HOLD = {'key': 'hold_s', 'label': 'Seen over', 'type': 'number', 'unit': 's',
        'min': 0.4, 'max': 10, 'step': 0.2, 'default': 2.0}
FRAC = {'key': 'hold_frac', 'label': 'In at least this share of frames', 'type': 'number',
        'min': 0.2, 'max': 1, 'step': 0.05, 'default': 0.6}
MIN_PX = {'key': 'min_height_px', 'label': 'Smallest person checked', 'type': 'number', 'unit': 'px tall',
          'min': 20, 'max': 400, 'step': 10, 'default': 80,
          'help': 'Smaller people are too few pixels to judge.'}
PCONF = {'key': 'min_conf', 'label': 'Person confidence', 'type': 'number',
         'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.4}
REARM = {'key': 'rearm_s', 'label': 'Same person alerts again after', 'type': 'number', 'unit': 's',
         'min': 5, 'max': 3600, 'step': 5, 'default': 120}


def part_of(box, person, top, bottom, widen=0.15):
    """True when box's centre lies in the person's box (widened at the sides) between `top` and `bottom`
    (shares of the person's height from the top)."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    x1, y1, x2, y2 = person
    pw, ph = x2 - x1, y2 - y1
    return x1 - widen * pw <= cx <= x2 + widen * pw and y1 + top * ph <= cy <= y1 + bottom * ph


class PersonCheck(UseCase):
    KIND, SEVERITY = 'person_check', 'warning'

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.evidence = Evidence(self.settings['hold_s'])
        self.last_alert = {}
        self.detail = {}
        self.shown = {}

    def labels(self):
        return self.shown

    def sign(self, person, others):
        raise NotImplementedError

    def message(self, person, detail):
        raise NotImplementedError

    def label(self, detail, share):
        """Text under the person's box on the inspection clip."""
        return f'{self.KIND.replace("_", " ")} {share:.0%}'

    def update(self, frame):
        s, t, w, h = self.settings, frame['t'], frame['width'], frame['height']
        polys = [to_pixels(z['polygon'], w, h) for z in self.zones]
        others = [o for o in frame['objects'] if o['cls'] != 'person']
        alerts, self.shown = [], {}
        for p in frame['objects']:
            if p['cls'] != 'person' or p['conf'] < s['min_conf'] or height(p['box']) < s['min_height_px']:
                continue
            zone = None
            if polys:
                fp = foot_point(p['box'])
                zone = next((z['name'] for z, poly in zip(self.zones, polys) if inside(fp, poly)), None)
                if zone is None and not touches_edge(p['box'], w, h):
                    continue
                if zone is None:                       # feet cut off by the picture edge: use the box middle
                    mid = ((p['box'][0] + p['box'][2]) / 2, (p['box'][1] + p['box'][3]) / 2)
                    zone = next((z['name'] for z, poly in zip(self.zones, polys) if inside(mid, poly)), None)
                    if zone is None:
                        continue
            got = self.sign(p, others)
            if got is None:
                continue
            yes, detail = got
            self.evidence.add(p['id'], t, yes)
            if yes:
                self.detail[p['id']] = detail
            n, r = self.evidence.frames(p['id']), self.evidence.ratio(p['id'])
            if n:
                text = self.label(self.detail.get(p['id']), r)
                if text:
                    self.shown[p['id']] = text
            if (yes and n >= 2 and r >= s['hold_frac'] - 1e-6 and self.evidence.full(p['id'])
                    and t - self.last_alert.get(p['id'], -1e9) >= s['rearm_s']):
                self.last_alert[p['id']] = t
                extra = [o for o in others if o.get('_for') == p['id']]
                alerts.append(self.alert(frame, self.KIND, self.message(p, self.detail[p['id']]),
                                         [p] + extra, severity=self.SEVERITY, zone=zone,
                                         frames_seen=n, share=round(r, 2)))
        for o in others:
            o.pop('_for', None)
        self.evidence.prune(t)
        return alerts
