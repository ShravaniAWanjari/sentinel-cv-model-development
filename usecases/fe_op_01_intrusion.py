"""FE-OP-01 Restricted zone / perimeter intrusion.

A person (or vehicle) whose feet are inside a restricted zone for at least `dwell_s` seconds raises an alert.
One alert per object per zone; it re-arms after the object has been outside for `rearm_s` seconds.
The engine is shared with the other zone rules (zone_rule.py).
"""
from .zone_rule import ZoneRule, WHO, DWELL, CONF, REARM


class Intrusion(ZoneRule):
    META = {
        'id': 'FE-OP-01',
        'name': 'Restricted zone / perimeter intrusion',
        'description': 'Alert when a person or vehicle enters a restricted zone and stays for a moment.',
        'zones': {'required': True, 'label': 'Restricted zone',
                  'help': 'Draw the ground area nobody may enter. The feet of a person decide in or out.'},
        'settings': [WHO, DWELL, CONF, REARM],
    }
