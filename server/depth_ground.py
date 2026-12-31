"""'Estimate from depth' for the ground setup: Depth Anything 3 guesses the whole camera from one frame.

DA3-BASE gives the lens and depth up to scale; the ground plane in that depth gives the tilt and roll; DA3METRIC-LARGE
gives depth in metres and so the camera height. Both models are Apache 2.0.

DA3 needs its own torch install, so it runs as a separate process from the folder in SENTINEL_DA3_DIR (default
sandbox/da3, see its README). The frame is written to a temporary folder and DA3 writes its answer there as JSON.
"""
from __future__ import annotations
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import cv2

from detection import frame_at
from usecases.ground import Ground

ROOT = Path(__file__).resolve().parent.parent
DA3_DIR = Path(os.environ.get('SENTINEL_DA3_DIR', ROOT / 'sandbox' / 'da3'))


class DepthUnavailable(RuntimeError):
    pass


def available():
    return (DA3_DIR / '.venv' / 'bin' / 'python').exists() and (DA3_DIR / 'ground_from_depth.py').exists()


def scale_from_people(params, people, width, height, person_m=1.7):
    """Factor that makes found people 1.7 m tall on the depth camera (median over people), or None."""
    g = Ground(params, width, height)
    ratios = sorted(person_m / h for m in people
                    if (h := g.height_of((m['a'][0] * width, m['a'][1] * height), (m['b'][0] * width, m['b'][1] * height))))
    return ratios[len(ratios) // 2] if len(ratios) >= 2 else None


def estimate(clip, t=0.0, people=None, timeout=300):
    """Camera params ({f, pitch, roll, height_m}) for the clip's frame at t seconds, plus what DA3 reported."""
    if not available():
        raise DepthUnavailable(f'Depth Anything 3 is not installed in {DA3_DIR} (see sandbox/da3/README.md)')
    t = min(max(t, 0.0), max(clip.get('seconds', 0) - 0.1, 0.0))
    with tempfile.TemporaryDirectory() as tmp:
        img = Path(tmp) / 'frame.jpg'
        out = Path(tmp) / 'out.json'
        cv2.imwrite(str(img), frame_at(clip['path'], t))
        env = dict(os.environ, PYTHONPATH=str(DA3_DIR / 'stubs'), HF_HOME=str(DA3_DIR / 'hf'), HF_HUB_OFFLINE='1')
        start = time.time()
        r = subprocess.run([str(DA3_DIR / '.venv' / 'bin' / 'python'), str(DA3_DIR / 'ground_from_depth.py'),
                            str(img), '--out', str(out)], cwd=DA3_DIR, env=env, capture_output=True, text=True,
                           timeout=timeout)
        if r.returncode != 0 or not out.exists():
            tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
            raise RuntimeError('Depth Anything 3 failed: ' + ' / '.join(tail))
        res = json.loads(out.read_text())[str(img)]
    params = {k: float(res['params'][k]) for k in ('f', 'pitch', 'roll', 'height_m')}
    out = {'params': params, 'scale_from': 'metric', 'people': 0, 'metric_height_m': round(params['height_m'], 2),
           'model': 'Depth Anything 3 (DA3-BASE + DA3METRIC-LARGE)', 'frame_t': t, 'ground_share': res.get('ground_share')}
    # DA3's metric scale runs 5-40% small on these cameras: when upright people are found, they set the size instead
    k = scale_from_people(params, people or [], clip['width'], clip['height'])
    if k and 0.5 < k < 2.5:
        params['height_m'] *= k
        out.update(scale_from='people', people=len(people), people_scale=round(k, 2))
    out['seconds'] = round(time.time() - start, 1)
    return out
