"""Tests of the rules added 28 Dec 2026 (zone family, lines, failure to stop, fire/smoke, phone, PPE)."""
import pytest
from usecases import create
from usecases.geometry import side, crosses
from usecases.motion import Trails

W, H = 1000, 1000
ZONE = [{'name': 'Yard', 'polygon': [[0.5, 0.5], [1.0, 0.5], [1.0, 1.0], [0.5, 1.0]]}]
LINE = [{'name': 'Gate', 'polygon': [[0.5, 0.0], [0.5, 1.0]]}]     # vertical; going down, side A is on the right


def frame(t, *objs):
    return {'t': round(t, 3), 'width': W, 'height': H, 'objects': list(objs)}


def obj(i, cls, x, y, w=40, h=100, conf=0.9):     # (x, y) = bottom centre
    return {'id': i, 'cls': cls, 'box': [x - w / 2, y - h, x + w / 2, y], 'conf': conf}


def run(rule, frames):
    return [a for f in frames for a in rule.update(f)]


# ---- shared helpers ----
def test_side_and_crossing():
    a, b = (500, 0), (500, 1000)
    assert side((600, 500), a, b) == 1 and side((400, 500), a, b) == -1
    assert crosses((400, 500), (600, 500), a, b) and not crosses((400, 500), (450, 500), a, b)
    assert not crosses((400, 1200), (600, 1200), a, b)        # past the end of the line


def test_trails_longest_still():
    tr = Trails()
    for k in range(10):
        tr.add(1, k * 0.2, (100 + (0 if 3 <= k <= 7 else 50 * k), 100))
    assert 0.7 <= tr.longest_still(1, 0, 5, step=0.2) <= 1.3


# ---- zone family ----
def test_dg_zone_people_and_unrelated_vehicles():
    r = create('FE-OP-27', {'allowed': ['truck'], 'dwell_s': 0.4}, ZONE)
    out = run(r, [frame(k / 5, obj(1, 'truck', 700, 800, 200, 150), obj(2, 'car', 800, 900, 200, 150),
                        obj(3, 'person', 600, 700)) for k in range(5)])
    assert sorted(a['objects'][0]['id'] for a in out) == [2, 3]


def test_lift_zone_only_while_equipment_there():
    r = create('FE-OP-03', {'watch': 'only while equipment is in the zone', 'dwell_s': 0.4}, ZONE)
    quiet = run(r, [frame(k / 5, obj(1, 'person', 700, 800)) for k in range(5)])
    busy = run(r, [frame(1 + k / 5, obj(1, 'person', 700, 800), obj(9, 'truck', 850, 950, 200, 200))
                   for k in range(5)])
    assert not quiet and len(busy) == 1 and 'equipment' in busy[0]['message']
    always = create('FE-OP-03', {'dwell_s': 0.4}, ZONE)
    assert len(run(always, [frame(k / 5, obj(1, 'person', 700, 800)) for k in range(5)])) == 1


def test_walkway_only_walkers_outside_alert():
    walk = [{'name': 'Walkway', 'polygon': [[0.0, 0.4], [1.0, 0.4], [1.0, 0.6], [0.0, 0.6]]}]
    r = create('FE-PS-18', {'dwell_s': 1.0}, walk)
    frames = [frame(k / 5, obj(1, 'person', 100 + 30 * k, 500),     # walking on the walkway
                    obj(2, 'person', 100 + 30 * k, 850),            # walking outside it
                    obj(3, 'person', 800, 850)) for k in range(15)]  # standing still outside
    out = run(r, frames)
    assert [a['objects'][0]['id'] for a in out] == [2]


# ---- line crossing ----
def test_line_crossing_direction():
    walk = [frame(k / 5, obj(1, 'person', 300 + 50 * k, 500), obj(2, 'person', 700 - 50 * k, 300)) for k in range(10)]
    both = run(create('FE-SC-01', {}, LINE), walk)
    assert sorted(a['objects'][0]['id'] for a in both) == [1, 2]
    one = run(create('FE-SC-01', {'direction': 'from side B to side A'}, LINE), walk)
    assert [a['objects'][0]['id'] for a in one] == [1] and one[0]['data']['direction'] == 'B→A'


def test_line_needs_two_points():
    with pytest.raises(ValueError):
        create('FE-SC-01', {}, ZONE)


# ---- failure to stop ----
STOP = [{'name': 'Stop line', 'polygon': [[0.0, 0.6], [1.0, 0.6]]}]      # horizontal; side A is above


def drive(stop_s, fps=5, speed=120):
    """A car (200 px wide) driving down the picture at `speed` px/s (about 0.6 car widths/s, ~10 km/h) across the
    stop line at y=600, standing still for stop_s seconds at y=560 first."""
    pts, t, y = [], 0.0, 300.0
    while y < 560:
        pts.append((t, y)); t += 1 / fps; y += speed / fps
    end = t + stop_s
    while t < end:
        pts.append((t, 560.0)); t += 1 / fps
    y = 560.0
    while y < 800:
        y += speed / fps; pts.append((t, y)); t += 1 / fps
    return [frame(t, obj(1, 'car', 500, y, 200, 120)) for t, y in pts]


@pytest.mark.parametrize('fps', [3, 5])
def test_failure_to_stop(fps):
    rolled = run(create('FE-OP-46', {'stop_s': 1.0}, STOP), drive(0, fps))
    stopped = run(create('FE-OP-46', {'stop_s': 1.0}, STOP), drive(1.6, fps))
    assert len(rolled) == 1 and rolled[0]['kind'] == 'failure_to_stop' and not stopped


def test_failure_to_stop_wrong_direction_ignored():
    out = run(create('FE-OP-46', {'direction': 'from side B to side A'}, STOP), drive(0))
    assert not out


# ---- fire and smoke ----
def test_fire_needs_several_frames_and_alerts_per_kind():
    r = create('FE-PV-01', {}, [])
    one_flash = run(r, [frame(0.0, obj(-1, 'fire', 500, 500, 100, 100, 0.8))] + [frame(k / 5) for k in range(1, 6)])
    assert not one_flash
    r = create('FE-PV-01', {}, [])
    out = run(r, [frame(k / 5, obj(-1, 'fire', 500, 500, 100, 100, 0.8), obj(-2, 'smoke', 500, 300, 300, 200, 0.6))
                  for k in range(6)])
    assert sorted((a['kind'], a['severity']) for a in out) == [('fire', 'critical'), ('smoke', 'warning')]


def test_fire_outside_watch_area_ignored():
    r = create('FE-PV-01', {}, ZONE)
    assert not run(r, [frame(k / 5, obj(-1, 'fire', 200, 200, 100, 100, 0.8)) for k in range(6)])


# ---- phone use ----
def test_phone_in_hand_alerts_phone_on_ground_does_not():
    r = create('FE-PS-10', {}, [])
    held = [frame(k / 5, obj(1, 'person', 500, 800, 80, 200), obj(-1, 'cell phone', 510, 680, 12, 20, 0.5))
            for k in range(10)]
    out = run(r, held)
    assert len(out) == 1 and [o['id'] for o in out[0]['objects']] == [1, -1]
    r = create('FE-PS-10', {}, [])
    floor = [frame(k / 5, obj(1, 'person', 500, 800, 80, 200), obj(-1, 'cell phone', 510, 800, 12, 10, 0.5))
             for k in range(10)]
    assert not run(r, floor)


# ---- PPE ----
def person_with(t, helmet=True, vest=True, bare=False):
    p = obj(1, 'person', 500, 800, 80, 200)
    objs = [p]
    if helmet:
        objs.append(obj(-1, 'helmet', 500, 630, 40, 30, 0.7))
    if bare:
        objs.append(obj(-1, 'no helmet', 500, 630, 40, 30, 0.7))
    if vest:
        objs.append(obj(-2, 'vest', 500, 720, 70, 80, 0.7))
    return frame(t, *objs)


def test_ppe_missing_helmet():
    ok = run(create('FE-PS-01', {}, []), [person_with(k / 5) for k in range(15)])
    bad = run(create('FE-PS-01', {}, []), [person_with(k / 5, helmet=False, bare=True) for k in range(15)])
    assert not ok and len(bad) == 1 and bad[0]['message'] == 'Person without helmet'


def test_ppe_unseen_counts_only_when_set():
    frames = [person_with(k / 5, helmet=False) for k in range(15)]
    assert not run(create('FE-PS-01', {}, []), frames)                  # default: only a bare head counts
    assert len(run(create('FE-PS-01', {'missing_if_unseen': 'yes'}, []), frames)) == 1


def test_area_rules_refuse_two_point_zones():
    with pytest.raises(ValueError):
        create('FE-OP-01', {}, LINE)


@pytest.mark.parametrize('fps', [3, 5])
def test_person_check_waits_for_the_whole_hold(fps):
    r = create('FE-PS-01', {'hold_s': 2.0}, [])
    out = run(r, [person_with(k / fps, helmet=False, bare=True) for k in range(4 * fps)])
    assert len(out) == 1 and out[0]['t'] >= 2.0 - 1 / fps - 0.01


@pytest.mark.parametrize('fps', [3, 5])
def test_fire_waits_for_the_whole_hold(fps):
    r = create('FE-PV-01', {'hold_s': 1.0}, [])
    out = run(r, [frame(k / fps, obj(-1, 'fire', 500, 500, 100, 100, 0.8)) for k in range(3 * fps)])
    assert len(out) == 1 and out[0]['t'] >= 1.0 - 1 / fps - 0.01


@pytest.mark.parametrize('fps', [3, 5])
def test_trails_do_not_invent_a_stop_at_the_start(fps):
    tr = Trails()
    for k in range(6):
        tr.add(1, k / fps, (100 + 30 * k, 100))          # moving steadily from the first frame
    assert tr.longest_still(1, 0, 10, step=1 / fps) <= 1 / fps + 1e-6
