"""Ground model: round trips, and the fit recovering a made-up camera from the kind of clicks an admin makes."""
import math, random
import pytest
from usecases.ground import Ground, solve, report

W, H = 1280, 720
TRUE = {'f': 0.75, 'pitch': math.radians(22), 'roll': math.radians(1.5), 'height_m': 7.0}


def frac(px):
    return [px[0] / W, px[1] / H]


def length(g, a, b, label='len', jitter=0.0):
    """Measurement of a real ground segment a->b (metres), as clicked on the picture (with click noise in px)."""
    pa, pb = g.to_image(*a), g.to_image(*b)
    r = random.Random(hash((a, b)))
    pa = (pa[0] + r.uniform(-jitter, jitter), pa[1] + r.uniform(-jitter, jitter))
    pb = (pb[0] + r.uniform(-jitter, jitter), pb[1] + r.uniform(-jitter, jitter))
    return {'kind': 'length', 'a': frac(pa), 'b': frac(pb), 'metres': math.dist(a, b), 'label': label}


def person(g, x, z, h=1.7):
    return {'kind': 'height', 'a': frac(g.to_image(x, z)), 'b': frac(g.to_image(x, z, h)), 'metres': 1.7, 'label': 'Person'}


def test_round_trip():
    g = Ground(TRUE, W, H)
    for x, z in [(0, 10), (-5, 25), (8, 60)]:
        px = g.to_image(x, z)
        gx, gz = g.to_ground(px)
        assert gx == pytest.approx(x, abs=1e-6) and gz == pytest.approx(z, abs=1e-6)
        assert g.height_of(px, g.to_image(x, z, 1.7)) == pytest.approx(1.7, abs=1e-6)
    assert g.to_ground((640, 0)) is None or g.to_ground((640, 0))[1] > 0      # top row: far or sky


def test_fit_recovers_camera_from_bays_and_people():
    g = Ground(TRUE, W, H)
    setup = {'measurements': [
        length(g, (-4, 12), (-1.5, 12), 'Bay width', jitter=2),
        length(g, (2, 20), (2, 25), 'Bay length', jitter=2),
        length(g, (-3, 35), (-3, 47.19), '40 ft container', jitter=2),
        person(g, 1, 15), person(g, -2, 30),
    ]}
    p = solve(setup, W, H)
    assert p['height_m'] == pytest.approx(7.0, rel=0.1)
    assert math.degrees(p['pitch']) == pytest.approx(22, abs=2)
    fit = Ground(p, W, H)
    # a new 10 m stretch along the road, far away, is measured within 5%
    d = fit.distance(g.to_image(4, 40), g.to_image(4, 50))
    assert d == pytest.approx(10, rel=0.05)
    rep = report(setup, p, W, H)
    assert rep['quality'] in ('good', 'fair') and rep['error_pct'] < 10


def test_report_flags_bad_click_and_missing_depth():
    g = Ground(TRUE, W, H)
    sideways = {'measurements': [length(g, (-4, 12), (-1.5, 12), 'Bay width'), length(g, (0, 30), (3.5, 30), 'Lane')]}
    rep = report(sideways, solve(sideways, W, H), W, H)
    assert any('away from the camera' in a for a in rep['advice'])
    bad = {'measurements': sideways['measurements'] + [length(g, (2, 20), (2, 25), 'Bay length'),
                                                         dict(length(g, (-3, 35), (-3, 47.19)), metres=4.0, label='Wrong value')]}
    rep = report(bad, solve(bad, W, H), W, H)
    assert rep['quality'] == 'poor' and any("'Wrong value'" in a for a in rep['advice'])


def test_people_only_and_known_mast_height():
    g = Ground(TRUE, W, H)
    setup = {'measurements': [person(g, x, z) for x, z in [(-3, 10), (2, 14), (0, 22), (4, 30), (-5, 40)]],
             'camera_height_m': 7.0}
    fit = Ground(solve(setup, W, H), W, H)
    assert fit.distance(g.to_image(0, 15), g.to_image(0, 25)) == pytest.approx(10, rel=0.1)


def test_no_measurements():
    assert solve({'measurements': []}, W, H) is None
    assert report({'measurements': []}, None, W, H)['quality'] == 'none'


def test_horizon_fixes_tilt_with_one_length():
    g = Ground(TRUE, W, H)
    (x1, y1), (x2, y2) = g.horizon()
    hz = {'kind': 'horizon', 'a': frac((100, y1 + (y2 - y1) * 100 / W)), 'b': frac((1180, y1 + (y2 - y1) * 1180 / W))}
    setup = {'measurements': [hz, length(g, (2, 20), (2, 25), 'Bay length'), person(g, -2, 15)]}
    p = solve(setup, W, H)
    assert math.degrees(p['pitch']) == pytest.approx(22, abs=1)
    assert solve({'measurements': [hz]}, W, H) is None            # a horizon alone has no scale
