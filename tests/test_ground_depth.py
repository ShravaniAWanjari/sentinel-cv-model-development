"""Ground setup with a depth estimate (Depth Anything 3) as the starting camera."""
import math
from usecases import ground as G

W, H = 1280, 720
DP = {'f': 0.9, 'pitch': 0.25, 'roll': 0.0, 'height_m': 5.0}


def _length(g, a, b, metres=None):
    """A length measurement between two ground points (x, z) in metres, as the page stores it."""
    pa, pb = g.to_image(*a), g.to_image(*b)
    real = metres if metres is not None else math.dist(a, b)
    return {'kind': 'length', 'a': [pa[0] / W, pa[1] / H], 'b': [pb[0] / W, pb[1] / H], 'metres': real, 'weight': 1}


def test_depth_alone_is_used_as_it_is():
    setup = {'measurements': [], 'depth': {'params': DP, 'scale_from': 'metric'}}
    assert G.solve(setup, W, H) == DP
    rep = G.report(setup, DP, W, H)
    assert rep['quality'] == 'poor' and rep['camera']['height_m'] == 5.0      # no known size yet
    people = dict(setup, depth={'params': DP, 'scale_from': 'people', 'people': 6})
    assert G.report(people, DP, W, H)['quality'] == 'fair'


def test_known_camera_height_overrides_depth_height():
    setup = {'measurements': [], 'camera_height_m': 8.0, 'depth': {'params': DP}}
    assert G.solve(setup, W, H)['height_m'] == 8.0


def test_measurements_that_agree_keep_the_depth_camera():
    g = G.Ground(DP, W, H)
    ms = [_length(g, (-3, 10), (3, 10)), _length(g, (0, 8), (0, 20)), _length(g, (2, 15), (6, 15))]
    p = G.solve({'measurements': ms, 'depth': {'params': DP}}, W, H)
    assert abs(p['height_m'] - 5.0) < 0.1 and abs(p['pitch'] - 0.25) < 0.01


def test_a_known_length_sets_the_scale_but_keeps_the_depth_tilt():
    g = G.Ground(DP, W, H)
    ms = [_length(g, (-3, 10), (3, 10), metres=7.5)]          # depth's scale was 20% small
    p = G.solve({'measurements': ms, 'depth': {'params': DP, 'scale_from': 'metric'}}, W, H)
    assert 5.6 < p['height_m'] < 6.4 and abs(p['pitch'] - 0.25) < 0.03


def test_people_scale_depth_camera():
    from server.depth_ground import scale_from_people
    small = dict(DP, height_m=4.0)                            # depth says 4 m, truth is 5 m
    g = G.Ground(DP, W, H)
    people = []
    for x, z in [(-2, 8), (1, 12), (3, 18)]:
        foot, top = g.to_image(x, z), g.to_image(x, z, up=1.7)
        people.append({'a': [foot[0] / W, foot[1] / H], 'b': [top[0] / W, top[1] / H]})
    assert abs(scale_from_people(small, people, W, H) - 1.25) < 0.02
    assert scale_from_people(small, people[:1], W, H) is None


def test_without_depth_nothing_changes():
    assert G.solve({'measurements': []}, W, H) is None
