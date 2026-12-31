"""FE-PV-01 Fire and smoke detection.

Uses the fire add-on model (D-Fire YOLOv8n: classes fire and smoke). Fire and smoke are two separate alerts, each
with its own severity (fire critical, smoke warning), as the product library has two rules. A detection counts in
a frame when its confidence is at least `min_conf`, it covers at least `min_area_pct` % of the picture and (when
watch areas are drawn) its box overlaps one. An alert needs the detection in at least `hold_frac` of the frames
over the last `hold_s` seconds (and in at least 2 frames), so one flash, reflection or headlight does not alert.
Each kind alerts again only after `rearm_s` seconds.
"""
from .base import UseCase
from .geometry import to_pixels, box_meets_polygon
from .motion import Evidence


class FireSmoke(UseCase):
    META = {
        'id': 'FE-PV-01',
        'name': 'Fire and smoke',
        'description': 'Alert on visible fire or smoke.',
        'models': ['fire'],
        'zones': {'required': False, 'label': 'Watch area',
                  'help': 'Optional. Leave empty to watch the whole picture, or draw areas to watch (e.g. leave out '
                          'a chimney or a welding bay).'},
        'settings': [
            {'key': 'detect', 'label': 'Detect', 'type': 'multiselect', 'options': ['fire', 'smoke'],
             'default': ['fire', 'smoke']},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.4},
            {'key': 'hold_s', 'label': 'Seen over', 'type': 'number', 'unit': 's',
             'min': 0.4, 'max': 10, 'step': 0.2, 'default': 1.0},
            {'key': 'hold_frac', 'label': 'In at least this share of frames', 'type': 'number',
             'min': 0.3, 'max': 1, 'step': 0.05, 'default': 0.6},
            {'key': 'min_area_pct', 'label': 'Smallest size', 'type': 'number', 'unit': '% of picture',
             'min': 0, 'max': 5, 'step': 0.01, 'default': 0.02},
            {'key': 'rearm_s', 'label': 'Alert again after', 'type': 'number', 'unit': 's',
             'min': 5, 'max': 3600, 'step': 5, 'default': 300},
        ],
    }
    SEVERITY = {'fire': 'critical', 'smoke': 'warning'}

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.kinds = [k for k in self.settings['detect'] if k in self.SEVERITY]
        if not self.kinds:
            raise ValueError("FE-PV-01: choose fire, smoke or both under 'Detect'")
        self.evidence = Evidence(self.settings['hold_s'])   # per kind: seen in each recent frame
        self.last_alert = {}

    def update(self, frame):
        s, t, w, h = self.settings, frame['t'], frame['width'], frame['height']
        polys = [to_pixels(z['polygon'], w, h) for z in self.zones]
        alerts = []
        for kind in self.kinds:
            hits = [o for o in frame['objects'] if o['cls'] == kind and o['conf'] >= s['min_conf']
                    and (o['box'][2] - o['box'][0]) * (o['box'][3] - o['box'][1]) >= s['min_area_pct'] / 100 * w * h
                    and (not polys or any(box_meets_polygon(o['box'], p) for p in polys))]
            ev = self.evidence
            ev.add(kind, t, hits)
            seen, frames = ev.frames(kind), len(ev.seen[kind])
            if (hits and seen >= 2 and ev.ratio(kind) >= s['hold_frac'] - 1e-6 and ev.full(kind)
                    and t - self.last_alert.get(kind, -1e9) >= s['rearm_s']):
                self.last_alert[kind] = t
                best = max(hits, key=lambda o: o['conf'])
                alerts.append(self.alert(frame, kind, f"{kind.capitalize()} detected", [best],
                                         severity=self.SEVERITY[kind], frames_seen=seen, frames=frames))
        return alerts
