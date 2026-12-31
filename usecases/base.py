"""What every use case looks like. The server, the web page and (later) the Angular app only rely on this.

A use case is a class with:
- META: id, name, what the zones mean, and the settings form (a list of fields)
- __init__(settings, zones, ground): settings = {key: value}, zones = [{"name", "polygon": [[x, y], ...] in 0-1}],
  ground = the camera's fitted ground params (see ground.py) or None
- META['ground']: 'required' (rule measures metres and cannot run without it), 'optional', or absent
- update(frame) -> list of alerts. `frame` is the detection contract (see detection/README.md).
- META['output'] = 'report' (optional): the use case never alerts while running; at the end of the clip (or of a
  reporting period) finish(last_frame) returns one report (same shape as an alert, kind e.g. 'heatmap').

Rules never import the detector, OpenCV or the server. They keep their own state between frames.
"""
from __future__ import annotations
from .ground import Ground

VEHICLES = {'car', 'motorcycle', 'bus', 'truck'}
CLASS_GROUPS = {'person': {'person'}, 'vehicle': VEHICLES}


def expand_classes(names):
    out = set()
    for n in names:
        out |= CLASS_GROUPS.get(n, {n})
    return out


class UseCase:
    META = {
        'id': 'FE-XX-00',
        'name': 'Use case name',
        'description': '',
        'zones': {'required': False, 'label': 'Zone', 'help': ''},
        'settings': [],     # fields: {key, label, type: number|bool|select|multiselect, default, min, max, step, options, unit, help}
    }

    def __init__(self, settings: dict | None = None, zones: list | None = None, ground: dict | None = None):
        self.settings = self.defaults()
        self.settings.update({k: v for k, v in (settings or {}).items() if v is not None})
        self.zones = zones or []
        if self.META['zones'].get('required') and not self.zones:
            raise ValueError(f"{self.META['id']} needs at least one zone")
        if self.META['zones'].get('corners') != 2:          # areas need 3 points or more; only line rules take 2
            for z in self.zones:
                if len(z['polygon']) < 3:
                    raise ValueError(f"{self.META['id']}: zone '{z['name']}' needs at least 3 points")
        self.ground_params = ground
        self._ground = None
        if self.META.get('ground') == 'required' and not ground:
            raise ValueError(f"{self.META['id']} measures in metres: set up the ground for this camera first "
                             "(Clips, Ground button)")

    def ground(self, frame):
        """The camera's ground model for this frame size, or None when the camera has no ground setup."""
        if not self.ground_params:
            return None
        key = (frame['width'], frame['height'])
        if self._ground is None or (self._ground.w, self._ground.h) != key:
            self._ground = Ground(self.ground_params, *key)
        return self._ground

    @classmethod
    def defaults(cls):
        return {f['key']: f['default'] for f in cls.META['settings']}

    def update(self, frame: dict) -> list:
        raise NotImplementedError

    def labels(self) -> dict:
        """Optional: {track id: short text} for the objects of the last frame (e.g. measured speed), shown on
        the inspection clip only. Rules that measure something override this; alerts never depend on it."""
        return {}

    def finish(self, frame) -> list:
        """Called once after the last frame (end of the clip or reporting period). Report use cases return their
        report here; alerting use cases return nothing."""
        return []

    def alert(self, frame, kind, message, objects, severity='warning', zone='', **data):
        """Alert format shared by all use cases."""
        return {'usecase': self.META['id'], 't': frame['t'], 'kind': kind, 'severity': severity,
                'message': message, 'objects': [{'id': o['id'], 'cls': o['cls'], 'box': o['box']} for o in objects],
                'zone': zone, 'data': data}
