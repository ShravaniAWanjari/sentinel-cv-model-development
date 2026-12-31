"""FE-OP-03 Person under suspended load / lift-zone intrusion.

Alert when a person is inside a crane or lift zone. The zone is either always watched (draw it for the area a
lift happens in), or only while equipment is in it: a truck, bus or other vehicle whose box overlaps the zone
(the COCO detector sees forklifts, reach stackers and straddle carriers mostly as trucks). Same engine as FE-OP-01
(zone_rule.py).

Not covered with the pretrained detector: the suspended load itself and its projected travel path (needs a
load / spreader model).
"""
from .base import expand_classes
from .geometry import box_meets_polygon, to_pixels
from .zone_rule import ZoneRule, CONF, REARM, setting, DWELL

ALWAYS = 'always'
EQUIPMENT = 'only while equipment is in the zone'


class LiftZone(ZoneRule):
    META = {
        'id': 'FE-OP-03',
        'name': 'Person under suspended load / lift zone',
        'description': 'Alert when a person is inside a crane or lift zone.',
        'zones': {'required': True, 'label': 'Lift zone',
                  'help': 'Draw the ground area under the lift: where the load hangs and moves, with a margin.'},
        'settings': [
            {'key': 'watch', 'label': 'Watch the zone', 'type': 'select', 'options': [ALWAYS, EQUIPMENT],
             'default': ALWAYS},
            {'key': 'equipment', 'label': 'Equipment', 'type': 'multiselect',
             'options': ['truck', 'bus', 'car'], 'default': ['truck', 'bus'],
             'help': 'Used with "only while equipment is in the zone".'},
            setting(DWELL, default=0.5), CONF, REARM,
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        if self.settings['watch'] not in (ALWAYS, EQUIPMENT):
            raise ValueError(f"FE-OP-03: 'watch' must be one of: {ALWAYS}; {EQUIPMENT}")
        self.classes = {'person'}
        self.equipment = expand_classes(self.settings['equipment'])
        self.busy = set()

    def observe(self, frame):
        self.busy = set()
        if self.settings['watch'] != EQUIPMENT:
            return
        w, h = frame['width'], frame['height']
        for z in self.zones:
            poly = to_pixels(z['polygon'], w, h)
            if any(o['cls'] in self.equipment and o['conf'] >= self.settings['min_conf']
                   and box_meets_polygon(o['box'], poly) for o in frame['objects']):
                self.busy.add(z['name'])

    def active(self, frame, region):
        return self.settings['watch'] == ALWAYS or region in self.busy

    def message(self, o, region):
        return f"Person in lift zone {region}" + (' while equipment works there' if region in self.busy else '')
