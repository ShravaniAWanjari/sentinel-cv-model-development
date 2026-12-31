"""FE-PS-10 Phone use where not allowed.

Uses the COCO "cell phone" class of the main detector (no extra model). A person counts as using a phone in a
frame when a phone box (confidence at least `phone_conf`) has its centre in the person's box, between the head and
the hips (top 75 %), sides widened by 15 %. An alert needs that in at least `hold_frac` of the frames over the
last `hold_s` seconds. Optional zones: only people inside them are checked (e.g. the quay apron, a crossing).

Limits: phones are small; a phone held against the ear and seen side on, or a person far from the camera (under
`min_height_px` tall), is often missed. In-cab phone use needs a camera that sees into the cab.
"""
from .person_check import PersonCheck, part_of, HOLD, FRAC, MIN_PX, PCONF, REARM


class PhoneUse(PersonCheck):
    KIND, SEVERITY = 'phone_use', 'warning'
    META = {
        'id': 'FE-PS-10',
        'name': 'Mobile phone use where not allowed',
        'description': 'Alert when a person is using a phone in an area where phones are not allowed.',
        'zones': {'required': False, 'label': 'No-phone area',
                  'help': 'Optional. Draw where phone use is not allowed; leave empty for the whole picture.'},
        'settings': [
            {'key': 'phone_conf', 'label': 'Phone confidence', 'type': 'number',
             'min': 0.1, 'max': 0.9, 'step': 0.05, 'default': 0.3},
            {**HOLD, 'default': 1.6}, {**FRAC, 'default': 0.5}, {**MIN_PX, 'default': 120}, PCONF, REARM,
        ],
    }

    def sign(self, person, others):
        phones = [o for o in others if o['cls'] == 'cell phone' and o['conf'] >= self.settings['phone_conf']
                  and part_of(o['box'], person['box'], 0.0, 0.75)]
        if phones:
            best = max(phones, key=lambda o: o['conf'])
            best['_for'] = person['id']
            return True, round(best['conf'], 2)
        return False, None

    def message(self, person, detail):
        return f'Person using a phone (phone {detail:.2f})'

    def label(self, detail, share):
        return f'phone {share:.0%}'
