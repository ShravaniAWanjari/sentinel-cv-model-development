# usecases

Rules only. Each use case is one file with one class. Input: the detection frame JSON
(`../detection/README.md`). Output: a list of alerts. No detector, OpenCV, server or file access, and only the
Python standard library, so each file can be ported to TypeScript (Angular) line by line.

| File | Use case |
|---|---|
| `fe_op_01_intrusion.py` | FE-OP-01 Restricted zone / perimeter intrusion (zone family) |
| `fe_op_03_lift_zone.py` | FE-OP-03 Person under suspended load / lift zone (zone family; optional "only while equipment is in the zone") |
| `fe_op_09_proximity.py` | FE-OP-09 Pedestrian–vehicle / equipment proximity |
| `fe_op_10_speeding.py` | FE-OP-10 Vehicle speeding |
| `fe_op_11_wrong_direction.py` | FE-OP-11 Wrong direction / counterflow |
| `fe_op_14_stopped_vehicle.py` | FE-OP-14 Unauthorised parking / stopped vehicle (keeps the time when a parked car's track id changes) |
| `fe_op_27_dg_zone.py` | FE-OP-27 Exclusion zone around dangerous goods (zone family; people + vehicles, serving vehicle types can be allowed) |
| `fe_op_46_failure_to_stop.py` | FE-OP-46 Failure to stop at a stop line (2-point line; must stand still for N s before crossing) |
| `fe_ps_01_ppe.py` | FE-PS-01 PPE helmet / vest (person check; needs the PPE add-on model) |
| `fe_ps_10_phone_use.py` | FE-PS-10 Phone use (person check; COCO cell phone in the hand area) |
| `fe_ps_18_walkway.py` | FE-PS-18 Walkway / crossing not used (zone family; one region "outside every walkway", walking people only) |
| `fe_pv_01_fire_smoke.py` | FE-PV-01 Fire and smoke (fire add-on model; two alerts, fire critical, smoke warning) |
| `fe_sc_01_line_crossing.py` | FE-SC-01 Line crossing / virtual fence (2-point line, direction A→B / B→A) |

Shared pieces:

| File | What |
|---|---|
| `zone_rule.py` | zone family engine: feet in a region for `dwell_s` → one alert, re-arms after `rearm_s`. A use case overrides `regions`, `active`, `eligible`, `message` |
| `person_check.py` | per-person sign seen in enough recent frames (phone in hand, helmet missing) → one alert per person |
| `motion.py` | `Trails` (smoothed positions, distance moved, longest time standing still), `Evidence` (share of recent frames with a sign) |
| `geometry.py` | points, boxes, polygons; lines: `side`, `crosses`, `check_line` |
| `ground.py` | camera ground model and fit (shared by all rules that measure in metres) |

## Shape of a use case

```python
class MyRule(UseCase):
    META = {'id': 'FE-XX-00', 'name': '...', 'description': '...',
            'zones': {'required': True, 'label': 'Zone', 'help': '...'},
            'settings': [{'key': 'dwell_s', 'label': 'Inside for at least', 'type': 'number',
                          'unit': 's', 'min': 0, 'max': 30, 'step': 0.5, 'default': 1.0}]}

    def update(self, frame):          # called once per analysed frame, keeps its own state
        return [self.alert(frame, 'kind', 'message', objects, severity='warning')]
```

- `META['settings']` is the settings form: the web page draws it from this list (types `number`, `bool`,
  `select`, `multiselect`), so a new use case needs no page changes.
- Zones are polygons in fractions of the frame (0–1): `{"name": "Berth 3", "polygon": [[0.6, 0.5], ...]}`.
- `META['zones']['corners'] = 2` makes each zone a line (2 points); side A is on the left going from point 1 to 2,
  and the page and the clip mark A and B.
- `META['models'] = ['fire']` asks for detector add-ons; their objects (e.g. `fire`, `smoke`, `helmet`) arrive in
  the same frame with negative ids that are only unique within the frame.
- `META['zones']['corners'] = 4` means each zone is exactly 4 corners in order (1–2 across one end, 3–4 across the
  other): the page numbers them and closes the zone itself.
- `META['ground'] = 'required' | 'optional'`: the rule measures in metres. It gets the camera's ground setup as the
  third argument and calls `self.ground(frame)` for a `ground.Ground` (`to_ground(pixel)` → metres, `distance`,
  `from_camera`, `height_of`). `ground.py` also has the fit (`solve`, `report`) used by the Ground page.
- Optional `labels()` → `{track id: text}` is drawn under each box on the inspection clip (e.g. measured speed).
- Alert: `{usecase, t, kind, severity (warning|critical), message, objects: [{id, cls, box}], zone, data}`.
- `META['output'] = 'report'`: the use case never alerts; `finish(last_frame)` is called after the last frame and
  returns one report (alert shape, `t` = None, e.g. kind `heatmap` with the grid, trails and busiest spot in `data`).
- Register the class in `__init__.py`.
