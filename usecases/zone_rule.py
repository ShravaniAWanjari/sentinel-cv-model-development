"""Zone / line intrusion family (product workbook rule family): one engine, several use cases.

An object of the chosen classes whose feet are in a region for at least `dwell_s` seconds raises one alert; it
re-arms after the object has been out of the region for `rearm_s` seconds. A region is, by default, each drawn
zone ("inside it"); a use case can change what the regions are (e.g. "outside every walkway"), when a region is
active (e.g. "only while equipment is in the lift zone") and which objects count (e.g. "only people walking").

Used by FE-OP-01 restricted zone, FE-OP-27 dangerous-goods zone, FE-OP-03 lift zone and FE-PS-18 walkway not used.
Standard library only.
"""
from .base import UseCase, expand_classes
from .geometry import foot_point, inside, to_pixels

# settings every zone rule shares (a use case lists the ones it wants, with its own defaults)
WHO = {'key': 'classes', 'label': 'Who', 'type': 'multiselect', 'options': ['person', 'vehicle'], 'default': ['person']}
DWELL = {'key': 'dwell_s', 'label': 'Inside for at least', 'type': 'number', 'unit': 's',
         'min': 0, 'max': 30, 'step': 0.5, 'default': 1.0}
CONF = {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
        'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.4}
REARM = {'key': 'rearm_s', 'label': 'Alert again after leaving for', 'type': 'number', 'unit': 's',
         'min': 1, 'max': 600, 'step': 1, 'default': 30}


def setting(base, **changes):
    return {**base, **changes}


class ZoneRule(UseCase):
    KIND, SEVERITY = 'intrusion', 'critical'

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.classes = expand_classes(self.settings.get('classes', ['person']))
        self.first_in = {}      # (track id, region) -> time first seen in it
        self.last_in = {}       # (track id, region) -> time last seen in it
        self.alerted = set()    # (track id, region)
        self.prev_t = None
        self.step = 0.0         # time one analysed frame stands for (1 / analysis rate)

    # ---- what a use case can change ----
    def regions(self, frame):
        """[(region name, test(point) -> bool)]. Default: inside each drawn zone."""
        w, h = frame['width'], frame['height']
        return [(z['name'], (lambda poly: lambda p: inside(p, poly))(to_pixels(z['polygon'], w, h))) for z in self.zones]

    def active(self, frame, region):
        """Whether the region is watched in this frame."""
        return True

    def eligible(self, o, frame):
        """Whether this object counts at all."""
        return o['cls'] in self.classes and o['conf'] >= self.settings['min_conf']

    def message(self, o, region):
        return f"{o['cls'].capitalize()} in {region}"

    def observe(self, frame):
        """Called once per frame before the regions are checked (e.g. to keep movement history)."""

    # ---- engine ----
    def update(self, frame):
        t, s = frame['t'], self.settings
        if self.prev_t is not None and t > self.prev_t:
            self.step = t - self.prev_t
        self.prev_t = t
        self.observe(frame)
        alerts = []
        objs = [o for o in frame['objects'] if self.eligible(o, frame)]
        for name, test in self.regions(frame):
            if not self.active(frame, name):
                continue
            for o in objs:
                if not test(foot_point(o['box'])):
                    continue
                key = (o['id'], name)
                if key in self.last_in and t - self.last_in[key] > s['rearm_s']:
                    self.first_in.pop(key, None)
                    self.alerted.discard(key)
                self.first_in.setdefault(key, t)
                self.last_in[key] = t
                # each frame counts for the time it stands for, so 1 s at 3 fps = 3 frames, at 5 fps = 5 frames
                inside_s = t - self.first_in[key] + self.step
                if key not in self.alerted and inside_s >= s['dwell_s'] - 0.01:   # times are rounded to 1 ms
                    self.alerted.add(key)
                    alerts.append(self.alert(frame, self.KIND, self.message(o, name), [o], severity=self.SEVERITY,
                                             zone=name, inside_s=round(inside_s, 1)))
            # an object that left the region and came back later starts its dwell again
            for key in [k for k in self.first_in if k[1] == name]:
                if t - self.last_in[key] > max(1.0, 2 * self.step) and key not in self.alerted:
                    self.first_in.pop(key)
        return alerts
