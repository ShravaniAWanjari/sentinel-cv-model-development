"""Ground setup from one frame with Depth Anything 3 (Apache 2.0 models only).

  DA3-BASE         -> camera focal length (intrinsics) and depth up to scale  => lens, tilt (pitch) and roll
  DA3METRIC-LARGE  -> depth in metres (metres = focal_px * output / 300)        => camera height

Steps: back-project every pixel to 3D, find the ground with RANSAC (the biggest plane in the lower part of the picture
whose normal points roughly up), then read the camera's height and tilt off that plane. The result uses the same four
numbers as usecases/ground.py (f in picture widths, pitch, roll, height_m), so the existing setup page and every rule
can use it unchanged.

Runs in sandbox/da3/.venv (its own torch install):
  PYTHONPATH=stubs HF_HOME=hf .venv/bin/python ground_from_depth.py frame.jpg [more.jpg ...] [--out result.json]
"""
import argparse
import json
import math
import time
import warnings

import cv2
import numpy as np
import torch

warnings.filterwarnings('ignore')
from depth_anything_3.api import DepthAnything3   # noqa: E402

DEV = 'mps' if torch.backends.mps.is_available() else 'cpu'


def load(name):
    t = time.time()
    m = DepthAnything3.from_pretrained(name).to(DEV).eval()
    return m, time.time() - t


def infer(model, path):
    t = time.time()
    with torch.no_grad():
        p = model.inference([path])
    return p, time.time() - t


def backproject(depth, K):
    h, w = depth.shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    X = (xs - K[0, 2]) / K[0, 0] * depth
    Y = (ys - K[1, 2]) / K[1, 1] * depth
    return np.stack([X, Y, depth], -1)


def fit_ground(P, conf=None, iters=600, seed=0):
    """RANSAC plane on the lower 60% of the picture. Returns (unit up-normal n, distance d, inlier mask, share)."""
    h, w, _ = P.shape
    rows = np.arange(h)[:, None] >= int(0.4 * h)
    ok = rows & np.isfinite(P).all(-1) & (P[..., 2] > 0)
    if conf is not None:
        ok &= conf >= np.percentile(conf[ok], 30)
    pts = P[ok]
    rng = np.random.default_rng(seed)
    sub = pts[rng.choice(len(pts), min(len(pts), 40000), replace=False)]
    scale = np.median(sub[:, 2])
    thr = 0.02 * scale
    best = (None, 0)
    for _ in range(iters):
        a, b, c = sub[rng.choice(len(sub), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9:
            continue
        n /= np.linalg.norm(n)
        d = -n @ a
        if d < 0:                                   # orient: camera (origin) on the positive side
            n, d = -n, -d
        if n[1] > -0.3:                             # up must point up in the picture (camera y is down)
            continue
        inl = np.abs(sub @ n + d) < thr
        if inl.sum() > best[1]:
            best = ((n, d), inl.sum())
    (n, d), _ = best
    for _ in range(3):                              # refine on all inliers with least squares
        inl = np.abs(pts @ n + d) < thr
        Q = pts[inl]
        c = Q.mean(0)
        _, _, vt = np.linalg.svd(Q - c, full_matrices=False)
        n = vt[2] if vt[2] @ -c > 0 else -vt[2]     # camera on the positive side
        if n[1] > 0:
            n = -n
        d = -n @ c
    mask = np.zeros(P.shape[:2], bool)
    full = np.isfinite(P).all(-1)
    mask[full] = np.abs(P[full] @ n + d) < thr
    return n, float(d), mask, float(inl.mean())


def to_params(n, d, fx, width):
    """Unit up-vector n in camera coords (x right, y down, z forward) -> usecases/ground.py params."""
    a, b, c = n
    pitch = math.asin(max(-1.0, min(1.0, -c)))
    roll = math.atan2(a, -b)
    return {'f': float(fx / width), 'pitch': pitch, 'roll': roll, 'height_m': d}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('images', nargs='+')
    ap.add_argument('--out', default='da3_ground.json')
    a = ap.parse_args()
    base, tb = load('depth-anything/DA3-BASE')
    metric, tm = load('depth-anything/DA3METRIC-LARGE')
    print(f'loaded base {tb:.1f}s, metric {tm:.1f}s on {DEV}', flush=True)
    res = {}
    for path in a.images:
        pb, sb = infer(base, path)
        pm, sm = infer(metric, path)
        depth = pb.depth[0]
        K = pb.intrinsics[0].astype(np.float64)
        h, w = depth.shape
        P = backproject(depth, K)
        n, d_rel, mask, share = fit_ground(P, pb.conf[0] if pb.conf is not None else None)
        params = to_params(n, d_rel, K[0, 0], w)
        # metric depth: resize to the base resolution; metres = focal_px * output / 300, with the focal from DA3-BASE
        mo = cv2.resize(pm.depth[0].astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        fpx = (K[0, 0] + K[1, 1]) / 2
        metres = fpx * mo / 300.0
        Pm = backproject(metres, K)
        sel = mask & np.isfinite(Pm).all(-1)
        height_m = float(np.median(Pm[sel] @ n))     # distance of the ground points from the camera along up
        height_m = -height_m if height_m < 0 else height_m
        # same thing a second way: ratio of metric to relative depth on the ground pixels
        ratio = float(np.median(metres[sel] / np.maximum(depth[sel], 1e-6)))
        params['height_m'] = height_m
        res[path] = {'params': params, 'ground_share': round(share, 3), 'height_by_ratio': ratio * d_rel,
                     'size': [w, h], 'ms_base': round(sb * 1000), 'ms_metric': round(sm * 1000),
                     'fov_deg': math.degrees(2 * math.atan(w / 2 / K[0, 0]))}
        np.savez_compressed(path.rsplit('.', 1)[0] + '_da3.npz', depth=depth, metres=metres, ground=mask, K=K)
        print(path, json.dumps(res[path]), flush=True)
    json.dump(res, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
