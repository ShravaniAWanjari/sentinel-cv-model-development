"""FE-OP-27 Exclusion zone around hazardous (dangerous goods) cargo.

Keeps people and unrelated vehicles out of the zone drawn round containers with dangerous goods. Same engine as
FE-OP-01 (zone_rule.py); the difference is who counts: people and vehicles by default, and vehicle types that serve
the DG stack (e.g. trucks) can be allowed.
"""
from .zone_rule import ZoneRule, WHO, DWELL, CONF, REARM, setting


class DangerousGoodsZone(ZoneRule):
    META = {
        'id': 'FE-OP-27',
        'name': 'Exclusion zone around dangerous goods',
        'description': 'Alert when a person or an unrelated vehicle enters the zone round dangerous-goods cargo.',
        'zones': {'required': True, 'label': 'DG exclusion zone',
                  'help': 'Draw the ground area round the dangerous-goods containers, with the safety distance.'},
        'settings': [
            setting(WHO, default=['person', 'vehicle']),
            {'key': 'allowed', 'label': 'Vehicles allowed in', 'type': 'multiselect',
             'options': ['car', 'truck', 'bus', 'motorcycle'], 'default': [],
             'help': 'Vehicle types that serve the DG stack. People are never allowed.'},
            setting(DWELL, default=1.0), CONF, setting(REARM, default=60),
        ],
    }

    def eligible(self, o, frame):
        return super().eligible(o, frame) and o['cls'] not in set(self.settings['allowed'])

    def message(self, o, region):
        return f"{o['cls'].capitalize()} in dangerous-goods zone {region}"
