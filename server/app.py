"""Sentinel test server: clips, rules, runs, alerts + the web page.

    .venv/bin/python -m uvicorn server.app:app --port 8850
"""
from __future__ import annotations
import re, shutil
from pathlib import Path
import cv2
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import usecases
from usecases import ground as groundmod
from detection import info, frame_at
from .store import Store, DATA
from .runner import Runner, SNAPS, VIDEOS
from .people import find_people
from . import depth_ground

ROOT = Path(__file__).resolve().parent.parent
CLIPS = DATA / 'clips'
CLIPS.mkdir(parents=True, exist_ok=True)
store = Store()
runner = Runner(store)
app = FastAPI(title='Sentinel use-case testing')


def need(kind, id_):
    x = store.get(kind, id_)
    if x is None:
        raise HTTPException(404, f'{kind[:-1]} not found')
    return x


# ---- use cases ----
@app.get('/api/usecases')
def list_usecases():
    return usecases.catalogue()


# ---- clips ----
def _add_clip(name, path):
    d = info(path)
    if not d['frames']:
        raise HTTPException(400, 'not a readable video')
    return store.add('clips', {'name': name, 'path': str(path), **d})


@app.get('/api/clips')
def list_clips():
    return sorted(store.all('clips'), key=lambda c: -c['created'])


@app.post('/api/clips')
async def upload_clip(file: UploadFile = File(...), name: str = Form('')):
    safe = re.sub(r'[^A-Za-z0-9._-]+', '_', file.filename or 'clip.mp4')
    dest = CLIPS / safe
    i = 1
    while dest.exists():
        dest = CLIPS / f'{dest.stem}_{i}{dest.suffix}'
        i += 1
    with dest.open('wb') as f:
        shutil.copyfileobj(file.file, f)
    return _add_clip(name or Path(file.filename or safe).stem, dest)


class ClipPath(BaseModel):
    path: str
    name: str = ''


@app.post('/api/clips/from-path')
def clip_from_path(body: ClipPath):
    p = Path(body.path).expanduser()
    if not p.is_file():
        raise HTTPException(400, 'file not found')
    return _add_clip(body.name or p.stem, p)


@app.delete('/api/clips/{clip_id}')
def delete_clip(clip_id: str):
    if any(r['clip_id'] == clip_id for r in store.all('rules')):
        raise HTTPException(400, 'delete the rules on this clip first')
    clip = need('clips', clip_id)
    store.delete('clips', clip_id)
    p = Path(clip['path'])
    if p.parent == CLIPS and p.exists():                # only files we copied in, never the original
        p.unlink()
    return {'ok': True}


@app.get('/api/clips/{clip_id}/frame')
def clip_frame(clip_id: str, t: float = 0.0):
    clip = need('clips', clip_id)
    ok, jpg = cv2.imencode('.jpg', frame_at(clip['path'], min(max(t, 0), max(clip['seconds'] - 0.1, 0))))
    return Response(jpg.tobytes(), media_type='image/jpeg')


@app.get('/api/clips/{clip_id}/video')
def clip_video(clip_id: str):
    return FileResponse(need('clips', clip_id)['path'])


# ---- ground (one per camera; used by every rule that measures in metres) ----
class Measurement(BaseModel):
    kind: str = Field(pattern='^(length|height|horizon)$')
    a: list[float] = Field(min_length=2, max_length=2)
    b: list[float] = Field(min_length=2, max_length=2)
    metres: float = Field(default=0, ge=0, lt=1000)        # not used by 'horizon'
    label: str = ''
    weight: float = 1.0
    auto: bool = False
    t: float | None = None


class CameraParams(BaseModel):
    f: float = Field(gt=0.05, lt=20)
    pitch: float = Field(gt=-0.5, lt=1.6)
    roll: float = Field(gt=-0.6, lt=0.6)
    height_m: float = Field(gt=0.1, lt=500)


class DepthEstimate(BaseModel):
    params: CameraParams
    scale_from: str = 'metric'
    people: int = 0
    metric_height_m: float | None = None
    people_scale: float | None = None
    model: str = ''
    frame_t: float = 0.0
    ground_share: float | None = None
    seconds: float | None = None


class GroundSetup(BaseModel):
    measurements: list[Measurement] = []
    depth: DepthEstimate | None = None                     # camera guessed from one frame by Depth Anything 3
    camera_height_m: float | None = Field(default=None, gt=0, lt=200)
    lens: str = Field(default='normal', pattern='^(normal|wide|zoom)$')
    frame_t: float = 0.0


def _solve(clip, body: GroundSetup):
    setup = body.model_dump()
    params = groundmod.solve(setup, clip['width'], clip['height'])
    return {'setup': setup, 'params': params, 'report': groundmod.report(setup, params, clip['width'], clip['height'])}


@app.get('/api/ground/presets')
def ground_presets():
    return {'lengths': groundmod.LENGTH_PRESETS, 'heights': groundmod.HEIGHT_PRESETS, 'lenses': groundmod.LENSES}


@app.post('/api/clips/{clip_id}/ground/solve')
def ground_solve(clip_id: str, body: GroundSetup):
    """Fit without saving: the setup page calls this after every change to redraw the grid and the report."""
    return _solve(need('clips', clip_id), body)


@app.put('/api/clips/{clip_id}/ground')
def ground_save(clip_id: str, body: GroundSetup):
    clip = need('clips', clip_id)
    g = _solve(clip, body)
    if g['params'] is None:
        raise HTTPException(400, 'add at least one measurement, or estimate the camera from depth')
    return store.update('clips', clip_id, ground=g)


@app.delete('/api/clips/{clip_id}/ground')
def ground_delete(clip_id: str):
    need('clips', clip_id)
    return store.update('clips', clip_id, ground=None)


class DepthRequest(BaseModel):
    t: float = 0.0


@app.post('/api/clips/{clip_id}/ground/depth')
def ground_depth(clip_id: str, body: DepthRequest):
    """Camera guessed from the frame at t by Depth Anything 3 (takes ~10-20 s, most of it loading the models)."""
    try:
        clip = need('clips', clip_id)
        return depth_ground.estimate(clip, body.t, people=find_people(clip, store.all('runs')))
    except depth_ground.DepthUnavailable as e:
        raise HTTPException(503, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post('/api/clips/{clip_id}/ground/people')
def ground_people(clip_id: str):
    """Upright people in the clip as ~1.7 m height measurements (uses saved detections when the clip was run)."""
    return find_people(need('clips', clip_id), store.all('runs'))


# ---- rules ----
class Zone(BaseModel):
    name: str
    polygon: list[list[float]] = Field(min_length=2)     # 2 points = a line (line crossing, stop line)


class Rule(BaseModel):
    name: str
    usecase: str
    clip_id: str
    zones: list[Zone] = []
    settings: dict = {}
    fps: float = 5


def _check(body: Rule):
    if body.usecase not in usecases.REGISTRY:
        raise HTTPException(400, 'unknown use case')
    need('clips', body.clip_id)
    if body.fps not in (3, 5, 8):
        raise HTTPException(400, 'analysis rate must be 3, 5 or 8 frames a second')
    try:
        usecases.create(body.usecase, body.settings, [z.model_dump() for z in body.zones],
                        (need('clips', body.clip_id).get('ground') or {}).get('params'))
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(400, str(e))
    return body.model_dump()


@app.get('/api/rules')
def list_rules():
    return sorted(store.all('rules'), key=lambda r: -r['created'])


@app.post('/api/rules')
def add_rule(body: Rule):
    return store.add('rules', _check(body))


@app.put('/api/rules/{rule_id}')
def edit_rule(rule_id: str, body: Rule):
    need('rules', rule_id)
    return store.update('rules', rule_id, **_check(body))


@app.delete('/api/rules/{rule_id}')
def delete_rule(rule_id: str):
    need('rules', rule_id)
    store.delete('rules', rule_id)
    return {'ok': True}


# ---- runs ----
@app.post('/api/clips/{clip_id}/run')
def run_clip(clip_id: str, fps: int = 5):
    """Run button on a clip: every rule set on the clip; with no rule, detection only (annotated clip to inspect).
    Detection never runs on its own: only this and the rule Run button start it."""
    if store.get('clips', clip_id) is None:
        raise HTTPException(404, 'clip not found')
    if fps not in (3, 5, 8):
        raise HTTPException(400, 'fps must be 3, 5 or 8')
    rules = [r for r in store.all('rules') if r['clip_id'] == clip_id]
    if rules:
        return [runner.start(r['id']) for r in rules]
    return [runner.start(clip_id=clip_id, fps=fps)]


@app.post('/api/rules/{rule_id}/run')
def run_rule(rule_id: str):
    need('rules', rule_id)
    return runner.start(rule_id)


@app.get('/api/runs')
def list_runs():
    return sorted(store.all('runs'), key=lambda r: -r['created'])[:50]


# ---- alerts ----
@app.get('/api/alerts')
def list_alerts():
    return sorted(store.all('alerts'), key=lambda a: -a['created'])


@app.post('/api/alerts/{alert_id}/seen')
def seen(alert_id: str):
    need('alerts', alert_id)
    return store.update('alerts', alert_id, seen=True)


@app.delete('/api/alerts')
def clear_alerts():
    store.clear('alerts')
    return {'ok': True}


@app.get('/api/snapshots/{name}')
def snapshot(name: str):
    p = SNAPS / Path(name).name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)


@app.get('/api/videos/{name}')
def video(name: str):
    """Box-annotated clip of a run (H.264 MP4, one video frame per analysed frame)."""
    p = VIDEOS / Path(name).name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type='video/mp4')


app.mount('/', StaticFiles(directory=ROOT / 'web', html=True), name='web')
