"""Camera ground model: picture pixels <-> metres on a flat ground. Standard library only (ports line by line to
TypeScript; the web page has the same model in web/js/ground-model.js).

One per camera, shared by every rule that measures on the ground (speeding, wrong direction, proximity, ...).

Model: pinhole camera at `height_m` above flat ground, tilted down by `pitch`, turned around its view axis by `roll`,
with focal length `f` (in picture widths, so it works at any stream resolution). No lens distortion: fish-eye and
very wide lenses will be off towards the picture edges.

Nobody knows these four numbers, so they are *fitted* from things an admin can tell from the picture:
  - length: two points on the ground and their real distance ("this parking bay is 2.5 m wide")
  - height: the foot and the top of something standing upright and its real height ("this person is ~1.7 m")
  - horizon: two points on a far, flat horizon (sea, a long flat yard) where it meets the sky
  - camera height, if known ("the camera is on a 6 m pole")
  - a depth estimate (setup["depth"], from Depth Anything 3 via server/depth_ground.py): a full camera guess from one
    frame. With no measurements it is used as it is; with measurements it replaces the generic priors, so the clicks
    refine it instead of starting from a typical lens and a 6 m mast.
`solve()` does a least-squares fit with gentle priors (typical lens, no roll, ~6 m mast) so a couple of
measurements already give an estimate, and `report()` says how well they agree and what to add next.
"""
from __future__ import annotations
import math

# Common things with a known size, offered in the setup page.
LENGTH_PRESETS = [
    ('Parking bay, width', 2.5), ('Parking bay, length', 5.0), ('Road lane, width', 3.5),
    ('20 ft container, length', 6.06), ('40 ft container, length', 12.19), ('Container, width', 2.44),
    ('Car, length (typical)', 4.5), ('Truck trailer, length', 13.6), ('Pedestrian crossing stripe + gap', 1.0),
]
HEIGHT_PRESETS = [
    ('Person (adult)', 1.7), ('Container, one box', 2.59), ('Container, high cube', 2.9), ('Door', 2.1),
    ('Car, height', 1.5), ('Truck cab, height', 3.0), ('Truck with container, top', 4.0),
]
LENSES = {'normal': 60.0, 'wide': 90.0, 'zoom': 30.0}     # horizontal field of view guesses, degrees


class Ground:
    """Fitted camera. `params`: {f (picture widths), pitch (rad, down positive), roll (rad), height_m}."""

    def __init__(self, params, width, height):
        self.p = params
        self.w, self.h = width, height
        self.f = params['f'] * width
        self.cx, self.cy = width / 2.0, height / 2.0
        self.cp, self.sp = math.cos(params['pitch']), math.sin(params['pitch'])
        self.cr, self.sr = math.cos(params['roll']), math.sin(params['roll'])
        self.cam_h = params['height_m']

    # --- picture -> world ---
    def ray(self, x, y):
        """World direction of the pixel (x right, y up, z forward along the ground)."""
        u, v = x - self.cx, y - self.cy
        u, v = u * self.cr + v * self.sr, -u * self.sr + v * self.cr        # undo roll
        return (u, -v * self.cp - self.f * self.sp, -v * self.sp + self.f * self.cp)

    def to_ground(self, pt):
        """Pixel -> (x, z) metres on the ground (x sideways, z away from the camera), or None above the horizon."""
        dx, dy, dz = self.ray(*pt)
        if dy >= -1e-9:
            return None
        t = -self.cam_h / dy
        return (t * dx, t * dz)

    def distance(self, a, b):
        """Ground distance in metres between two pixels standing on the ground (None if either is above the horizon)."""
        ga, gb = self.to_ground(a), self.to_ground(b)
        if ga is None or gb is None:
            return None
        return math.hypot(ga[0] - gb[0], ga[1] - gb[1])

    def from_camera(self, pt):
        """Ground distance in metres from the foot of the camera mast to a pixel on the ground."""
        g = self.to_ground(pt)
        return None if g is None else math.hypot(*g)

    def height_of(self, foot, top):
        """Real height of an upright thing from its foot pixel (on the ground) and top pixel."""
        g = self.to_ground(foot)
        if g is None:
            return None
        dx, dy, dz = self.ray(*top)
        horiz = math.hypot(dx, dz)
        if horiz < 1e-9:
            return None
        t = math.hypot(*g) / horiz
        return self.cam_h + t * dy

    # --- world -> picture ---
    def to_image(self, x, z, up=0.0):
        """(x, z) metres on the ground, `up` metres above it -> pixel, or None when behind the camera."""
        py = up - self.cam_h
        # camera axes in world: right (1,0,0); down (0,-cos p,-sin p); forward (0,-sin p, cos p)
        down = -py * self.cp - z * self.sp
        fwd = -py * self.sp + z * self.cp
        if fwd <= 1e-6:
            return None
        u, v = self.f * x / fwd, self.f * down / fwd
        u, v = u * self.cr - v * self.sr, u * self.sr + v * self.cr          # apply roll
        return (u + self.cx, v + self.cy)

    def horizon(self):
        """Two pixels on the horizon line (where the flat ground would meet the sky)."""
        v = -self.f * math.tan(self.p['pitch'])
        out = []
        for u in (-self.cx, self.cx):
            out.append((u * self.cr - v * self.sr + self.cx, u * self.sr + v * self.cr + self.cy))
        return out

    def metres_per_pixel(self, pt):
        """Sideways ground metres covered by one pixel at this spot (for 'detail' hints)."""
        a, b = self.to_ground(pt), self.to_ground((pt[0] + 1, pt[1]))
        return None if a is None or b is None else math.hypot(a[0] - b[0], a[1] - b[1])


# ---------------------------------------------------------------- fitting

def default_f(lens='normal'):
    """Focal length in picture widths for a lens kind."""
    fov = LENSES.get(lens, LENSES['normal'])
    return 0.5 / math.tan(math.radians(fov) / 2)


def _horizon_off(g, m):
    """How far the clicked horizon points are from the model's horizon, in fractions of the picture height."""
    (x1, y1), (x2, y2) = g.horizon()
    n = math.hypot(x2 - x1, y2 - y1)
    offs = [((x2 - x1) * (y1 - py) - (x1 - px) * (y2 - y1)) / n for px, py in (m['a'], m['b'])]
    return max(offs, key=abs) / g.h


def _measured(g, m):
    """What the model says for one measurement (metres), or None if it cannot (point above the horizon)."""
    if m['kind'] == 'length':
        return g.distance(m['a'], m['b'])
    if m['kind'] == 'height':
        return g.height_of(m['a'], m['b'])
    return None


def _pixels(m, w, h):
    """Measurements store points as fractions of the picture; the fit works in pixels."""
    out = dict(m)
    out['a'] = (m['a'][0] * w, m['a'][1] * h)
    out['b'] = (m['b'][0] * w, m['b'][1] * h)
    return out


def _cost(vec, ms, w, h, setup):
    logf, pitch, roll, logh = vec
    if not (-0.2 < pitch < 1.55) or abs(roll) > 0.35:
        return 1e9
    g = Ground({'f': math.exp(logf), 'pitch': pitch, 'roll': roll, 'height_m': math.exp(logh)}, w, h)
    c = 0.0
    for m in ms:
        if m['kind'] == 'horizon':                        # 1% of the picture height off costs like 10% on a length
            r = _horizon_off(g, m) / 0.01
            c += m.get('weight', 1.0) * min(r * r, 25.0)
            continue
        got = _measured(g, m)
        if got is None or got <= 0:
            c += 25.0                                     # point would be in the sky: strongly wrong
            continue
        r = math.log(got / m['metres'])
        c += m.get('weight', 1.0) * min(r * r, 1.0) * 100  # log error, capped so one bad click can't dominate
    dp = (setup.get('depth') or {}).get('params')
    if dp:
        # depth estimate: firm on the camera's direction (about 3° of tilt, 10% on lens); loose on its scale, which
        # monocular depth gets wrong by 5-40% (people measure 1.2-1.6 m on it), so known sizes set the height
        c += ((logf - math.log(dp['f'])) / 0.1) ** 2
        c += ((pitch - dp['pitch']) / 0.05) ** 2
        c += ((roll - dp['roll']) / 0.02) ** 2
        if not setup.get('camera_height_m'):
            sd = 0.15 if setup['depth'].get('scale_from') == 'people' else 0.5
            c += ((logh - math.log(dp['height_m'])) / sd) ** 2
    else:
        # gentle priors: typical lens, little roll, camera on a mast
        c += ((logf - math.log(default_f(setup.get('lens', 'normal')))) / 0.5) ** 2
        c += (roll / 0.05) ** 2
        if not setup.get('camera_height_m'):
            c += ((logh - math.log(6.0)) / 1.2) ** 2
    if setup.get('camera_height_m'):
        c += ((logh - math.log(setup['camera_height_m'])) / 0.05) ** 2      # the admin knows it: trust it
    return c


def _nelder_mead(fn, x0, step, iters=400):
    n = len(x0)
    pts = [list(x0)] + [[x0[j] + (step[j] if i == j else 0) for j in range(n)] for i in range(n)]
    vals = [fn(p) for p in pts]
    for _ in range(iters):
        order = sorted(range(n + 1), key=lambda i: vals[i])
        pts, vals = [pts[i] for i in order], [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) < 1e-9:
            break
        c = [sum(p[j] for p in pts[:-1]) / n for j in range(n)]
        refl = [c[j] + (c[j] - pts[-1][j]) for j in range(n)]
        fr = fn(refl)
        if fr < vals[0]:
            exp = [c[j] + 2 * (c[j] - pts[-1][j]) for j in range(n)]
            fe = fn(exp)
            pts[-1], vals[-1] = (exp, fe) if fe < fr else (refl, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = refl, fr
        else:
            con = [c[j] + 0.5 * (pts[-1][j] - c[j]) for j in range(n)]
            fc = fn(con)
            if fc < vals[-1]:
                pts[-1], vals[-1] = con, fc
            else:
                for i in range(1, n + 1):
                    pts[i] = [pts[0][j] + 0.5 * (pts[i][j] - pts[0][j]) for j in range(n)]
                    vals[i] = fn(pts[i])
    i = min(range(n + 1), key=lambda k: vals[k])
    return pts[i], vals[i]


def _usable(m):
    return m['kind'] == 'horizon' or m.get('metres', 0) > 0


def solve(setup, width, height):
    """Fit the camera to the admin's measurements.

    setup: {"measurements": [{"kind": "length"|"height", "a": [x, y], "b": [x, y] (fractions 0-1), "metres": 2.5,
            "label": "...", "weight": 1}], "camera_height_m": optional, "lens": "normal"|"wide"|"zoom"}
    Returns params for `Ground`, or None without measurements (and no depth estimate).
    """
    ms = [_pixels(m, width, height) for m in setup.get('measurements', []) if _usable(m)]
    dp = (setup.get('depth') or {}).get('params')
    if not any(m['kind'] != 'horizon' for m in ms):
        if dp:                                           # depth estimate alone: use it (camera height if the admin knows it)
            out = dict(dp)
            if setup.get('camera_height_m'):
                out['height_m'] = setup['camera_height_m']
            return out
        return None                                      # a horizon alone gives the tilt but no scale
    f0 = math.log(dp['f'] if dp else default_f(setup.get('lens', 'normal')))
    h0 = math.log(setup.get('camera_height_m') or (dp['height_m'] if dp else 6.0))
    starts = [(f0, p0, 0.0, h0 + dh) for p0 in (0.1, 0.3, 0.5, 0.8, 1.1) for dh in (-0.7, 0.0, 0.7)]
    if dp:
        starts.insert(0, (f0, dp['pitch'], dp['roll'], h0))
    best = None
    for start in starts:
        x, v = _nelder_mead(lambda p: _cost(p, ms, width, height, setup), list(start), [0.3, 0.15, 0.03, 0.4])
        x, v = _nelder_mead(lambda p: _cost(p, ms, width, height, setup), x, [0.05, 0.03, 0.01, 0.1])
        if best is None or v < best[1]:
            best = (x, v)
    logf, pitch, roll, logh = best[0]
    return {'f': math.exp(logf), 'pitch': pitch, 'roll': roll, 'height_m': math.exp(logh)}


def report(setup, params, width, height):
    """How good the fit is, in words an admin can act on.

    Returns {quality: good|fair|poor|none, error_pct, rows: [{label, given, model, error_pct}], advice: [...],
    camera: {...}} where error_pct is the typical error expected on a new length (leave-one-out when possible).
    """
    ms = [m for m in setup.get('measurements', []) if _usable(m)]
    depth = setup.get('depth')
    if params and depth and not any(m['kind'] != 'horizon' for m in ms):
        people = depth.get('scale_from') == 'people'
        return {'quality': 'fair' if people else 'poor', 'error_pct': None, 'rows': [], 'counts': {'lengths': 0, 'heights': 0},
                'advice': [f"Camera direction from depth, size from {depth.get('people', 0)} people found in the clip. "
                           'Add a length you know to check it.' if people else
                           'Camera from depth alone: its sizes usually come out 5-40% small. Add a length you know or '
                           'Find people to set the scale.'],
                'camera': {'height_m': round(params['height_m'], 2), 'tilt_deg': round(math.degrees(params['pitch']), 1),
                           'roll_deg': round(math.degrees(params['roll']), 1),
                           'fov_deg': round(math.degrees(2 * math.atan(0.5 / params['f'])), 1)}}
    if not params or not ms:
        return {'quality': 'none', 'error_pct': None, 'rows': [], 'camera': None,
                'advice': ['Add at least two measurements: lengths of things lying on the ground you know, or '
                           'people standing (Find people in this clip does it for you).']}
    g = Ground(params, width, height)
    rows, errs = [], []
    for m in ms:
        if m['kind'] == 'horizon':
            off = 100 * _horizon_off(g, _pixels(m, width, height))
            rows.append({'label': m.get('label') or 'Horizon', 'kind': 'horizon', 'given': None, 'model': None,
                         'error_pct': round(off * 10, 1), 'off_pct': round(off, 2)})
            continue
        got = _measured(g, _pixels(m, width, height))
        err = None if got is None else 100 * (got / m['metres'] - 1)
        rows.append({'label': m.get('label') or m['kind'], 'kind': m['kind'], 'given': m['metres'],
                     'model': None if got is None else round(got, 2), 'error_pct': None if err is None else round(err, 1)})
        if err is not None and m['kind'] == 'length':
            errs.append(abs(err))
    # leave-one-out on the lengths: refit without each and see how well it is predicted (honest accuracy)
    loo = []
    lengths = [i for i, m in enumerate(ms) if m['kind'] == 'length']
    if len(ms) >= 3 and lengths:
        for i in lengths[:6]:
            rest = dict(setup, measurements=[m for j, m in enumerate(ms) if j != i])
            p = solve(rest, width, height)
            got = _measured(Ground(p, width, height), _pixels(ms[i], width, height)) if p else None
            if got:
                loo.append(abs(100 * (got / ms[i]['metres'] - 1)))
    typical = (sum(e * e for e in (loo or errs)) / len(loo or errs)) ** 0.5 if (loo or errs) else None

    advice = []
    n_len = len(lengths)
    n_h = sum(1 for m in ms if m['kind'] == 'height')
    if n_len == 0:
        advice.append('Add at least one length on the ground (a bay, a lane, a container). Heights alone fix the '
                      'scale sideways but not how fast distances shrink going away from the camera.')
    if len(ms) < 3:
        advice.append('Add one or two more measurements so they can be checked against each other.')
    # spread: near and far, sideways and away
    ys = [p[1] for m in ms if m['kind'] != 'horizon' for p in (m['a'], m['b'])]
    if ys and max(ys) - min(ys) < 0.25:
        advice.append('All measurements sit at a similar distance from the camera. Add one near and one far away.')
    away = 0
    for m in ms:
        if m['kind'] != 'length':
            continue
        a, b = g.to_ground((m['a'][0] * width, m['a'][1] * height)), g.to_ground((m['b'][0] * width, m['b'][1] * height))
        if a and b and abs(b[1] - a[1]) > abs(b[0] - a[0]):
            away += 1
    if n_len and not away:
        advice.append('All lengths run sideways. Add one that runs away from the camera (along a lane or a bay '
                      'length): speeds along the road depend on it.')
    bad = [r for r in rows if r['error_pct'] is None or abs(r['error_pct']) > 20]
    for r in bad:
        if r['kind'] == 'horizon':
            advice.append(f"The horizon you clicked is {abs(r['off_pct']):.1f}% of the picture away from where the other "
                          "measurements put it. Click it again on the sea or a far flat edge, or remove it.")
            continue
        off = 'a point is above the horizon' if r['error_pct'] is None else '%+.0f%%' % r['error_pct']
        advice.append(f"'{r['label']}' does not fit the others ({off}). Check its two clicks and its value, or remove it.")
    if typical is None:
        quality = 'fair' if len(ms) >= 2 else 'poor'
    elif typical <= 8 and len(ms) >= 3 and not bad:
        quality = 'good'
    elif not bad and (typical <= 15 or (len(ms) < 5 and typical <= 25)):
        quality = 'fair'              # few measurements make the leave-one-out check harsh: ask for more, not 'poor'
    else:
        quality = 'poor'
    if quality == 'good' and not advice:
        advice.append('Looks consistent. Check the grid lines up with the ground, and the ghost person matches real people.')
    return {'quality': quality, 'error_pct': None if typical is None else round(typical, 1), 'rows': rows,
            'advice': advice, 'counts': {'lengths': n_len, 'heights': n_h},
            'camera': {'height_m': round(params['height_m'], 2), 'tilt_deg': round(math.degrees(params['pitch']), 1),
                       'roll_deg': round(math.degrees(params['roll']), 1),
                       'fov_deg': round(math.degrees(2 * math.atan(0.5 / params['f'])), 1)}}
