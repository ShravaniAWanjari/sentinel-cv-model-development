"""FE-PS-18 Pedestrian walkway / crossing not used.

Draw the walkways and the designated crossings (any number of zones). A person walking with their feet outside
all of them for at least `dwell_s` seconds raises an alert. Only people who are walking count (moved at least
`walk_heights` of their own height in the last second), so someone standing at a work spot is not flagged.
Boxes cut by the picture edge are ignored (their feet are not in view). Same engine as FE-OP-01 (zone_rule.py),
with one region: "outside every walkway".
"""
from .geometry import foot_point, inside, to_pixels, touches_edge, height
from .motion import Trails
from .zone_rule import ZoneRule, CONF, REARM, setting, DWELL


class WalkwayNotUsed(ZoneRule):
    KIND, SEVERITY = 'walkway', 'warning'
    META = {
        'id': 'FE-PS-18',
        'name': 'Pedestrian walkway / crossing not used',
        'description': 'Alert when a person walks outside the marked walkways and crossings.',
        'zones': {'required': True, 'label': 'Walkway or crossing',
                  'help': 'Draw every walkway and designated crossing people may use. Walking anywhere else alerts.'},
        'settings': [
            setting(DWELL, label='Outside the walkways for at least', default=2.0),
            {'key': 'walk_heights', 'label': 'Counts as walking above', 'type': 'number', 'unit': 'heights/s',
             'min': 0.05, 'max': 2, 'step': 0.05, 'default': 0.25,
             'help': "How far a person must move in a second, in their own heights (0.25 ≈ 0.4 m/s)."},
            CONF, REARM,
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.classes = {'person'}
        self.trails = Trails(keep_s=3.0)
        self.walking = set()

    def observe(self, frame):
        self.walking = set()
        for o in frame['objects']:
            if o['cls'] != 'person' or o['conf'] < self.settings['min_conf']:
                continue
            self.trails.add(o['id'], frame['t'], foot_point(o['box']))
            moved = self.trails.moved(o['id'], 1.0)
            if moved is not None and moved >= self.settings['walk_heights'] * height(o['box']):
                self.walking.add(o['id'])
        self.trails.prune(frame['t'])

    def eligible(self, o, frame):
        return (super().eligible(o, frame) and o['id'] in self.walking
                and not touches_edge(o['box'], frame['width'], frame['height']))

    def regions(self, frame):
        w, h = frame['width'], frame['height']
        polys = [to_pixels(z['polygon'], w, h) for z in self.zones]
        return [('outside the walkways', lambda p: not any(inside(p, poly) for poly in polys))]

    def message(self, o, region):
        return 'Person walking outside the walkways'
