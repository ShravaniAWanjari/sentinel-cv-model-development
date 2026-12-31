"""FE-OP-46 Failure to stop at a stop line / sign / crossing.

Draw the stop line with 2 points (side A is on the left going from point 1 to point 2) and set which way traffic
crosses it. A vehicle that crosses the line that way without having stood still for `stop_s` seconds in the
`look_back_s` seconds before raises an alert.

Standing still: the ground point stays within `still_m` metres when the camera has a ground setup, otherwise
within 15 % of the vehicle's box width. A vehicle first seen less than 2 s before it crosses is not judged (we
cannot tell whether it stopped). Line crossing and movement history are shared with FE-SC-01 (fe_sc_01_line_crossing.py,
motion.py).
"""
from .base import UseCase, expand_classes
from .geometry import foot_point, touches_edge, check_line
from .motion import Trails
from .fe_sc_01_line_crossing import LineWatch, lines_px, A_TO_B, B_TO_A, EITHER


class FailureToStop(UseCase):
    META = {
        'id': 'FE-OP-46',
        'name': 'Failure to stop at stop line / crossing',
        'description': 'Alert when a vehicle crosses a stop line without stopping first.',
        'ground': 'optional',
        'zones': {'required': True, 'label': 'Stop line', 'corners': 2,
                  'help': 'Click 2 points along the stop line on the road. Side A is on the left going from point 1 '
                          'to point 2; set below which way traffic crosses.'},
        'settings': [
            {'key': 'direction', 'label': 'Traffic crosses', 'type': 'select', 'options': [A_TO_B, B_TO_A, EITHER],
             'default': A_TO_B},
            {'key': 'stop_s', 'label': 'Must stand still for', 'type': 'number', 'unit': 's',
             'min': 0.4, 'max': 10, 'step': 0.2, 'default': 1.0},
            {'key': 'look_back_s', 'label': 'Within the last', 'type': 'number', 'unit': 's',
             'min': 2, 'max': 30, 'step': 1, 'default': 8,
             'help': 'How long before reaching the line the stop must have happened.'},
            {'key': 'still_m', 'label': 'Counts as still within', 'type': 'number', 'unit': 'm',
             'min': 0.1, 'max': 2, 'step': 0.1, 'default': 0.5,
             'help': "Used when the camera has a ground setup. Without one: 15 % of the vehicle's width."},
            {'key': 'classes', 'label': 'Vehicles', 'type': 'multiselect',
             'options': ['car', 'truck', 'bus', 'motorcycle'], 'default': ['car', 'truck', 'bus', 'motorcycle']},
            {'key': 'min_conf', 'label': 'Detection confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.35},
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        check_line(self.zones, self.META['id'])
        s = self.settings
        if s['direction'] not in (EITHER, A_TO_B, B_TO_A):
            raise ValueError(f"FE-OP-46: 'direction' must be one of: {A_TO_B}; {B_TO_A}; {EITHER}")
        self.classes = expand_classes(s['classes'])
        self.trails = Trails(keep_s=s['look_back_s'] + 2)    # pixels, for the crossing
        self.ground_trails = Trails(keep_s=s['look_back_s'] + 2)   # metres, for standing still (with ground)
        self.watch = LineWatch()
        self.first_seen = {}
        self.alerted = set()
        self.prev_t, self.step = None, 0.0
        self.shown = {}

    def labels(self):
        return self.shown

    def update(self, frame):
        s, t, w, h = self.settings, frame['t'], frame['width'], frame['height']
        g = self.ground(frame)
        if self.prev_t is not None and t > self.prev_t:
            self.step = t - self.prev_t
        self.prev_t = t
        want = {EITHER: {'A→B', 'B→A'}, A_TO_B: {'A→B'}, B_TO_A: {'B→A'}}[s['direction']]
        lines = lines_px(self.zones, w, h)
        alerts, self.shown = [], {}
        for o in frame['objects']:
            if o['cls'] not in self.classes or o['conf'] < s['min_conf'] or touches_edge(o['box'], w, h):
                continue
            tid, fp = o['id'], foot_point(o['box'])
            self.first_seen.setdefault(tid, t)
            pt = self.trails.add(tid, t, fp)
            gp = g.to_ground(fp) if g is not None else None
            if gp is not None:
                self.ground_trails.add(tid, t, gp)
            since = t - s['look_back_s']
            if gp is not None:
                still = self.ground_trails.longest_still(tid, since, s['still_m'], self.step)
            else:
                still = self.trails.longest_still(tid, since, 0.15 * (o['box'][2] - o['box'][0]), self.step)
            if still >= 1.0:
                self.shown[tid] = f'stopped {still:.1f} s'
            for name, way in self.watch.crossings(tid, pt, lines):
                key = (tid, name)
                if way not in want or key in self.alerted:
                    continue
                self.alerted.add(key)            # judged once per line, stopped or not
                if t - self.first_seen[tid] < 2.0 or still >= s['stop_s'] - 0.01:
                    continue
                alerts.append(self.alert(frame, 'failure_to_stop',
                                         f"{o['cls'].capitalize()} crossed {name} without stopping "
                                         f"(still {still:.1f} s of {s['stop_s']:g} s)",
                                         [o], severity='critical', zone=name, stopped_s=round(still, 1),
                                         direction=way))
        self.trails.prune(t)
        self.ground_trails.prune(t)
        self.watch.forget(self.trails.pts)
        return alerts
