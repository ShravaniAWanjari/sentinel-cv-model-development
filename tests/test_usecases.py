"""Rule tests on made-up frames: no detector, no video."""
import pytest
from usecases import create, catalogue, REGISTRY
from usecases.geometry import inside, point_box_gap

W, H = 1000, 1000
ZONE = [{'name': 'Yard', 'polygon': [[0.5, 0.5], [1.0, 0.5], [1.0, 1.0], [0.5, 1.0]]}]


def frame(t, *objs):
    return {'t': t, 'width': W, 'height': H, 'objects': list(objs)}


def person(i, x, y, h=100, conf=0.9):        # (x, y) = feet
    return {'id': i, 'cls': 'person', 'box': [x - 20, y - h, x + 20, y], 'conf': conf}


def truck(i, x, y, w=200, h=150, conf=0.9):  # (x, y) = bottom centre
    return {'id': i, 'cls': 'truck', 'box': [x - w / 2, y - h, x + w / 2, y], 'conf': conf}


def run(rule, frames):
    return [a for f in frames for a in rule.update(f)]


def test_geometry():
    sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert inside((5, 5), sq) and inside((10, 5), sq) and not inside((11, 5), sq)
    assert point_box_gap((15, 5), [0, 0, 10, 10]) == 5 and point_box_gap((5, 5), [0, 0, 10, 10]) == 0


def test_catalogue_is_complete():
    for meta in catalogue():
        assert meta['id'] in REGISTRY and meta['settings']
        for f in meta['settings']:
            assert {'key', 'label', 'type', 'default'} <= set(f)


# ---- FE-OP-01 ----
def test_intrusion_after_dwell():
    r = create('FE-OP-01', {'dwell_s': 1.0}, ZONE)
    out = run(r, [frame(t / 5, person(1, 400 + t * 40, 800)) for t in range(15)])   # walks in at x=500 (t=0.5s)
    assert len(out) == 1 and out[0]['usecase'] == 'FE-OP-01' and out[0]['zone'] == 'Yard'
    assert out[0]['t'] == pytest.approx(1.4, abs=0.01)    # frames at 0.6 .. 1.4 s = 5 frames x 0.2 s = 1 s inside


def test_intrusion_dwell_counts_frames_at_3fps():
    r = create('FE-OP-01', {'dwell_s': 1.0}, ZONE)
    frames = [frame(t / 3, person(1, 700 if 3 <= t <= 5 else 300, 800)) for t in range(10)]
    out = run(r, frames)                                   # inside at 1.0, 1.33, 1.67 s = 3 frames = 1 s
    assert len(out) == 1 and out[0]['t'] == pytest.approx(5 / 3, abs=0.01)


def test_intrusion_brief_visit_no_alert():
    r = create('FE-OP-01', {'dwell_s': 1.0}, ZONE)
    frames = [frame(t / 5, person(1, 600 if 3 <= t <= 5 else 300, 800)) for t in range(20)]
    assert run(r, frames) == []


def test_intrusion_outside_and_wrong_class():
    r = create('FE-OP-01', {}, ZONE)
    assert run(r, [frame(t / 5, person(1, 300, 800), truck(2, 800, 800)) for t in range(20)]) == []
    r2 = create('FE-OP-01', {'classes': ['vehicle']}, ZONE)
    assert len(run(r2, [frame(t / 5, truck(2, 800, 800)) for t in range(20)])) == 1


def test_intrusion_one_alert_per_object():
    r = create('FE-OP-01', {'dwell_s': 0.5}, ZONE)
    out = run(r, [frame(t / 5, person(1, 700, 800), person(2, 800, 900)) for t in range(30)])
    assert sorted(a['objects'][0]['id'] for a in out) == [1, 2]


def test_intrusion_low_confidence_ignored():
    r = create('FE-OP-01', {'min_conf': 0.5}, ZONE)
    assert run(r, [frame(t / 5, person(1, 700, 800, conf=0.3)) for t in range(20)]) == []


def test_intrusion_needs_zone():
    with pytest.raises(ValueError):
        create('FE-OP-01', {}, [])


# ---- FE-OP-09 ----
def test_proximity_moving_vehicle_close():
    r = create('FE-OP-09', {'distance_m': 3.0, 'hold_s': 0.4})
    # person 100 px tall = 1.7 m. Truck drives right at the same depth (its bottom level with the feet).
    frames = [frame(t / 5, person(1, 500, 500), truck(2, 100 + t * 40, 520)) for t in range(15)]
    out = run(r, frames)
    assert len(out) == 1 and out[0]['kind'] == 'proximity'
    assert out[0]['data']['distance_m'] <= 3.0


def test_proximity_parked_vehicle_ignored():
    r = create('FE-OP-09', {})
    frames = [frame(t / 5, person(1, 500, 500), truck(2, 560, 600)) for t in range(20)]
    assert run(r, frames) == []
    r2 = create('FE-OP-09', {'moving_only': False})
    assert len(run(r2, frames)) == 1


def test_proximity_far_vehicle_no_alert():
    r = create('FE-OP-09', {'distance_m': 3.0})
    frames = [frame(t / 5, person(1, 100, 300), truck(2, 400 + t * 40, 900)) for t in range(15)]
    assert run(r, frames) == []


def test_proximity_watch_area():
    r = create('FE-OP-09', {}, [{'name': 'Quay', 'polygon': [[0, 0], [0.2, 0], [0.2, 0.2], [0, 0.2]]}])
    frames = [frame(t / 5, person(1, 500, 500), truck(2, 200 + t * 40, 710)) for t in range(15)]
    assert run(r, frames) == []          # the person is outside the watch area


def test_proximity_depth_gap_counts_more():
    # truck 60 px above the feet (depth gap): 60/100*1.7 = 1.0 m flat, 2.5 m with depth weight 2.5
    frames = [frame(t / 5, person(1, 500, 500), truck(2, 300 + t * 40, 440)) for t in range(15)]
    assert len(run(create('FE-OP-09', {'distance_m': 2.0, 'depth_weight': 1.0}), frames)) == 1
    assert run(create('FE-OP-09', {'distance_m': 2.0, 'depth_weight': 2.5}), frames) == []


# ---- speeding and wrong direction: a real camera model (7 m mast, tilted 22 degrees down) ----
import math
from usecases.ground import Ground

GP = {'f': 0.75, 'pitch': math.radians(22), 'roll': 0.0, 'height_m': 7.0}
CAM = Ground(GP, W, H)
ROAD = [{'name': 'Road', 'polygon': [[0.0, 0.3], [1.0, 0.3], [1.0, 1.0], [0.0, 1.0]]}]
# lane running away from the camera: end 1-2 near (z = 12 m), end 3-4 far (z = 40 m)
LANE = [{'name': 'Lane', 'polygon': [[CAM.to_image(-2, 12)[0] / W, CAM.to_image(-2, 12)[1] / H],
                                     [CAM.to_image(2, 12)[0] / W, CAM.to_image(2, 12)[1] / H],
                                     [CAM.to_image(2, 40)[0] / W, CAM.to_image(2, 40)[1] / H],
                                     [CAM.to_image(-2, 40)[0] / W, CAM.to_image(-2, 40)[1] / H]]}]


def car_at(i, x, z, conf=0.9):
    """A car whose ground point is (x, z) metres: box 1.8 m wide, 1.5 m tall at that distance."""
    fx, fy = CAM.to_image(x, z)
    half = (CAM.to_image(x + 0.9, z)[0] - fx)
    top = CAM.to_image(x, z, 1.5)[1]
    return {'id': i, 'cls': 'car', 'box': [fx - half, top, fx + half, fy], 'conf': conf}


def test_ground_rules_need_ground():
    with pytest.raises(ValueError):
        create('FE-OP-10', {}, ROAD)
    with pytest.raises(ValueError):
        create('FE-OP-11', {}, LANE + [{'name': 'Tri', 'polygon': [[0, 0], [1, 0], [1, 1]]}], GP)


def test_speeding_alerts_fast_car():
    r = create('FE-OP-10', {'limit_kmh': 20}, ROAD, GP)
    out = run(r, [frame(k / 5, car_at(1, 0, 12 + 2 * k)) for k in range(14)])         # 2 m per 0.2 s = 36 km/h
    assert len(out) == 1 and out[0]['data']['speed_kmh'] == pytest.approx(36, abs=1)
    assert out[0]['severity'] == 'critical' and out[0]['t'] <= 2.0      # window 1 s + hold 0.6 s + 1 frame


def test_speed_is_the_same_near_and_far():
    for z0 in (10, 35):
        r = create('FE-OP-10', {'limit_kmh': 999}, ROAD, GP)
        run(r, [frame(k / 5, car_at(1, -4 + k, z0)) for k in range(9)])                  # sideways 5 m/s = 18 km/h
        assert r.shown[1] == pytest.approx(18, abs=0.5)


def test_speeding_slow_and_parked_no_alert():
    r = create('FE-OP-10', {'limit_kmh': 20}, ROAD, GP)
    assert run(r, [frame(k / 5, car_at(1, 0, 12 + k), car_at(2, 4, 20)) for k in range(25)]) == []   # 18 km/h


def test_speeding_one_frame_jump_ignored():
    r = create('FE-OP-10', {'limit_kmh': 20}, ROAD, GP)
    assert run(r, [frame(k / 5, car_at(1, 0, 20 if k != 6 else 30)) for k in range(20)]) == []


def test_speeding_same_at_3_and_5_fps():
    for fps in (3, 5):
        r = create('FE-OP-10', {'limit_kmh': 30}, ROAD, GP)
        out = run(r, [frame(k / fps, car_at(1, 0, 12 + 10 * k / fps)) for k in range(int(2.4 * fps) + 1)])  # 10 m/s
        assert len(out) == 1 and out[0]['data']['speed_kmh'] == pytest.approx(36, abs=1)


def test_wrong_direction():
    away = [frame(k / 5, car_at(1, 0, 14 + k)) for k in range(20)]          # 1 m per 0.2 s from end 1-2 to 3-4
    back = [frame(k / 5, car_at(2, 0, 38 - k)) for k in range(20)]
    assert run(create('FE-OP-11', {}, LANE, GP), away) == []
    out = run(create('FE-OP-11', {}, LANE, GP), back)
    assert len(out) == 1 and out[0]['data']['distance_m'] >= 5 and out[0]['t'] == pytest.approx(1.2, abs=0.21)
    rev = {'allowed': 'from end 3–4 to end 1–2'}
    assert run(create('FE-OP-11', rev, LANE, GP), back) == [] and len(run(create('FE-OP-11', rev, LANE, GP), away)) == 1


def test_wrong_direction_reversing_and_jitter():
    path = [20 + k for k in range(5)] + [24 - k for k in range(1, 10)]          # 4 m forward, then 9 m back
    assert len(run(create('FE-OP-11', {}, LANE, GP), [frame(k / 5, car_at(1, 0, z)) for k, z in enumerate(path)])) == 1
    jit = [frame(k / 5, car_at(2, 0, 25 + (1 if k % 2 else -1))) for k in range(40)]
    assert run(create('FE-OP-11', {}, LANE, GP), jit) == []


def test_edge_cut_boxes_ignored():
    r = create('FE-OP-10', {'limit_kmh': 5}, ROAD, GP)
    frames = [frame(k / 5, {'id': 1, 'cls': 'car', 'box': [0, 600, 100 + k * 60, 800], 'conf': 0.9}) for k in range(15)]
    assert run(r, frames) == []


def test_proximity_uses_ground_when_set():
    # person 2 m beside a moving car: alert with ground; the same scene with the person 6 m away: none
    def scene(px):
        return [frame(k / 5, car_at(1, 0, 15 + 0.5 * k), {'id': 9, 'cls': 'person', 'conf': 0.9,
                'box': [CAM.to_image(px, 15 + 0.5 * k)[0] - 10, CAM.to_image(px, 15 + 0.5 * k, 1.7)[1],
                        CAM.to_image(px, 15 + 0.5 * k)[0] + 10, CAM.to_image(px, 15 + 0.5 * k)[1]]}) for k in range(12)]
    near = run(create('FE-OP-09', {'distance_m': 3}, [], GP), scene(2.9))
    assert len(near) == 1 and near[0]['data']['distance_m'] == pytest.approx(2.0, abs=0.2)
    assert run(create('FE-OP-09', {'distance_m': 3}, [], GP), scene(7.0)) == []


def vehicle(i, cls, x, y, w=200, h=150, conf=0.9):
    return {'id': i, 'cls': cls, 'box': [x - w / 2, y - h, x + w / 2, y], 'conf': conf}


# ---- FE-OP-14 stopped vehicle ----
def test_stopped_vehicle_alerts_after_time():
    r = create('FE-OP-14', {'stopped_s': 5}, ZONE)
    jitter = lambda k: 3 if k % 2 else -3                     # a parked car's box shakes a few pixels
    out = run(r, [frame(k / 5, vehicle(1, 'car', 800 + jitter(k), 800)) for k in range(40)])
    assert len(out) == 1 and out[0]['t'] == pytest.approx(4.8, abs=0.01) and out[0]['data']['stopped_s'] >= 5


def test_stopped_vehicle_moving_or_outside_no_alert():
    r = create('FE-OP-14', {'stopped_s': 3}, ZONE)
    slow = [frame(k / 5, vehicle(1, 'car', 520 + 15 * k, 800), vehicle(2, 'car', 200, 800)) for k in range(30)]
    assert run(r, slow) == []                              # 75 px/s: leaves its circle (50 px) within a second


def test_stopped_vehicle_stop_and_go_restarts_time():
    xs = [600] * 10 + [600 + 40 * k for k in range(1, 6)] + [800] * 10   # 2 s still, moves, 2 s still
    r = create('FE-OP-14', {'stopped_s': 3}, ZONE)
    assert run(r, [frame(k / 5, vehicle(1, 'car', x, 800)) for k, x in enumerate(xs)]) == []


def test_stopped_vehicle_keeps_time_when_track_id_changes():
    frames = [frame(k / 5, vehicle(1 if k < 15 else 7, 'car', 800, 800)) for k in range(30)]  # new id at 3 s
    frames[15:17] = [frame(15 / 5), frame(16 / 5)]                                         # lost for 2 frames
    out = run(create('FE-OP-14', {'stopped_s': 5}, ZONE), frames)
    assert len(out) == 1 and out[0]['objects'][0]['id'] == 7 and out[0]['t'] == pytest.approx(4.8, abs=0.01)
    out = run(create('FE-OP-14', {'stopped_s': 5, 'forget_s': 0}, ZONE), frames)
    assert out == []                                       # without the memory the new id would start again


def test_stopped_vehicle_uses_metres_with_ground():
    # 0.3 m of drift per second near and far: still with ground (circle 1 m) for 3 s
    for z in (12, 35):
        r = create('FE-OP-14', {'stopped_s': 3, 'still_m': 1.0}, ROAD, GP)
        assert len(run(r, [frame(k / 5, car_at(1, 0.06 * k, z)) for k in range(18)])) == 1
        r = create('FE-OP-14', {'stopped_s': 3, 'still_m': 1.0}, ROAD, GP)
        assert run(r, [frame(k / 5, car_at(1, 0.6 * k, z)) for k in range(30)]) == []   # 3 m/s: moving


def test_stopped_vehicle_passing_vehicle_leaves_no_time_behind():
    # a truck drives through, then another stops on the same spot 3 s later: its time starts from zero
    passing = [frame(k / 5, vehicle(1, 'truck', 500 + 30 * k, 800)) for k in range(10)]
    gap = [frame(2 + k / 5) for k in range(15)]
    parked = [frame(5 + k / 5, vehicle(9, 'truck', 770, 800)) for k in range(20)]
    out = run(create('FE-OP-14', {'stopped_s': 3}, ZONE), passing + gap + parked)
    assert len(out) == 1 and out[0]['t'] == pytest.approx(5 + 2.8, abs=0.01)
