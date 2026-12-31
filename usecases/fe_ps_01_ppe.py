"""FE-PS-01 PPE non-compliance (helmet, hi-vis vest).

Needs the PPE add-on model (detection/models/ppe.pt; any YOLO model with helmet / no-helmet / vest / no-vest
classes, see detection/addons.py ADDONS). For each person tall enough to judge:
- helmet: a "helmet" box with its centre in the top 30 % of the person = wearing; a "no helmet" (bare head) box
  there = not wearing; neither = can't tell (or not wearing, when `missing_if_unseen` is "yes": tested on clips,
  crowded people whose vest the model missed then alerted wrongly, so it is off by default);
- vest: a "vest" box with its centre between 20 % and 75 % of the person's height = wearing; "no vest" there = not.
A person missing any required item in at least `hold_frac` of the frames over `hold_s` seconds raises one alert.
Optional zones: only people inside them are checked (PPE areas).
"""
from .person_check import PersonCheck, part_of, HOLD, FRAC, MIN_PX, PCONF, REARM

AREAS = {'helmet': (0.0, 0.3), 'vest': (0.2, 0.75)}


class PPE(PersonCheck):
    KIND, SEVERITY = 'ppe', 'warning'
    META = {
        'id': 'FE-PS-01',
        'name': 'PPE non-compliance (helmet, vest)',
        'description': 'Alert when a person is not wearing the required helmet or hi-vis vest.',
        'models': ['ppe'],
        'zones': {'required': False, 'label': 'PPE area',
                  'help': 'Optional. Draw where PPE is required; leave empty for the whole picture.'},
        'settings': [
            {'key': 'require', 'label': 'Required', 'type': 'multiselect', 'options': ['helmet', 'vest'],
             'default': ['helmet', 'vest']},
            {'key': 'item_conf', 'label': 'PPE confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.35},
            {'key': 'missing_if_unseen', 'label': 'No helmet / vest found counts as missing', 'type': 'select',
             'options': ['no', 'yes'], 'default': 'no',
             'help': '"no" (default): only a bare-head / no-vest detection counts; a helmet or vest the model '
                     'missed in a crowd does not alert. "yes": for models without bare-head / no-vest classes.'},
            HOLD, {**FRAC, 'default': 0.7}, MIN_PX, PCONF, REARM,
        ],
    }

    def __init__(self, settings=None, zones=None, ground=None):
        super().__init__(settings, zones, ground)
        self.require = [r for r in self.settings['require'] if r in AREAS]
        if not self.require:
            raise ValueError("FE-PS-01: choose helmet, vest or both under 'Required'")

    def sign(self, person, others):
        s = self.settings
        missing, unsure = [], 0
        for item in self.require:
            top, bottom = AREAS[item]
            near = [o for o in others if o['conf'] >= s['item_conf'] and part_of(o['box'], person['box'], top, bottom, 0.1)]
            has = [o for o in near if o['cls'] == item]
            lacks = [o for o in near if o['cls'] == f'no {item}']
            if lacks and (not has or max(o['conf'] for o in lacks) > max(o['conf'] for o in has)):
                missing.append(item)
                lacks[0]['_for'] = person['id']
            elif not has:
                if s['missing_if_unseen'] == 'yes':
                    missing.append(item)
                else:
                    unsure += 1
        if not missing and unsure:
            return None
        return bool(missing), missing

    def message(self, person, detail):
        return 'Person without ' + ' and '.join(detail)

    def label(self, detail, share):
        return f"no {'/'.join(detail)} {share:.0%}" if detail else None
