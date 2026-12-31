"""Runs a rule on its clip: detection frame by frame -> use case, to the end of the clip; every alert is saved.

Detection and rules meet only here, through the frame JSON. One run at a time (one GPU).
"""
from __future__ import annotations
import queue, threading, time, traceback
import json
import cv2
from detection import Detector, frames, info
import usecases
from .store import DATA
from .annotate import draw_frame, ClipWriter
from .heatmap import draw_layers

SNAPS = DATA / 'snapshots'
VIDEOS = DATA / 'videos'
FRAMES = DATA / 'frames'
SHOW_S = 1.5          # after an alert, its objects stay red and its banner stays on the clip this long


class Runner:
    def __init__(self, store):
        self.store = store
        self.q = queue.Queue()
        for d in (SNAPS, VIDEOS, FRAMES):
            d.mkdir(parents=True, exist_ok=True)
        for r in store.all('runs'):                       # runs cut off by a restart
            if r['status'] in ('queued', 'running'):
                store.update('runs', r['id'], status='failed', error='server restarted')
        threading.Thread(target=self._loop, daemon=True).start()

    def start(self, rule_id=None, clip_id=None, fps=5):
        """A rule run over the whole clip (every alert saved), or with clip_id only, a detection-only run."""
        run = self.store.add('runs', {'rule_id': rule_id, 'clip_id': clip_id, 'fps': fps, 'status': 'queued',
                                      'progress': 0.0, 'frames': 0})
        self.q.put(run['id'])
        return run

    def _loop(self):
        while True:
            run_id = self.q.get()
            try:
                self._run(run_id)
            except Exception as e:                        # keep the worker alive
                self.store.update('runs', run_id, status='failed', error=str(e), ended=time.time(),
                                  trace=traceback.format_exc()[-2000:])

    def _run(self, run_id):
        run = self.store.get('runs', run_id)
        if run.get('rule_id'):
            rule = self.store.get('rules', run['rule_id'])
            if rule is None:
                raise ValueError('rule was deleted')
            clip0 = self.store.get('clips', rule['clip_id']) or {}
            uc = usecases.create(rule['usecase'], rule.get('settings'), rule.get('zones'),
                                 (clip0.get('ground') or {}).get('params'))
        else:                                              # detection only: no rule, no alert, whole clip
            rule = {'id': None, 'name': 'Detection only', 'usecase': 'Detection', 'fps': run.get('fps', 5),
                    'clip_id': run['clip_id'], 'zones': []}
            uc = None
        clip = self.store.get('clips', rule['clip_id'])
        if clip is None:
            raise ValueError('clip was deleted')
        self.store.update('runs', run_id, clip_id=clip['id'])
        seconds = info(clip['path'])['seconds'] or 1.0
        self.store.update('runs', run_id, status='running', started=time.time())
        fps = rule.get('fps', 5)
        self.store.update('runs', run_id, fps=fps)        # the rule's rate, not the request default
        zones = rule.get('zones', [])
        min_conf = uc.settings.get('min_conf', 0.0) if uc else 0.0
        numbered = bool(uc and uc.META['zones'].get('corners'))
        video, log = f'{run_id}.mp4', open(FRAMES / f'{run_id}.jsonl', 'w')
        writer = ClipWriter(VIDEOS / video, fps)
        det, n, t = Detector(addons=uc.META.get('models', []) if uc else []), 0, 0.0
        frame, backdrop = None, None                      # backdrop: a frame from the middle, for reports
        saved, showing = [], []                           # alert ids saved; alerts still drawn on the clip
        try:
            for t, image in frames(clip['path'], fps):
                frame = det.detect(image, t)
                if backdrop is None or abs(t - seconds / 2) < abs(backdrop[0] - seconds / 2):
                    backdrop = (t, image.copy())
                log.write(json.dumps(frame) + '\n')
                n += 1
                alerts = uc.update(frame) if uc else []
                showing = [x for x in showing if t - x['t'] < SHOW_S] + alerts
                shown = draw_frame(image, frame, zones, min_conf, rule['usecase'], showing, numbered,
                                   uc.labels() if uc else None)
                writer.write(shown)                       # one video frame per analysed frame: video time = clip time
                for a in alerts:                          # save each alert with a picture of its frame
                    snap = f'{run_id}_{len(saved) + 1}.jpg'
                    pic = draw_frame(image, frame, zones, min_conf, rule['usecase'], [a], numbered,
                                     uc.labels() if uc else None)
                    cv2.imwrite(str(SNAPS / snap), pic, [cv2.IMWRITE_JPEG_QUALITY, 88])
                    saved.append(self.store.add('alerts', {**a, 'run_id': run_id, 'rule_id': rule['id'],
                                                           'rule_name': rule['name'], 'clip_id': clip['id'],
                                                           'clip_name': clip['name'], 'snapshot': snap, 'video': video,
                                                           'fps': fps, 'seen': False})['id'])
                if n % 5 == 0 or alerts:
                    self.store.update('runs', run_id, progress=round(min(1.0, t / seconds), 3), frames=n,
                                      alerts=len(saved))
        finally:
            writer.close()
            log.close()
        # end of the clip: report use cases (e.g. FE-OP-20 workforce activity) give their report now
        reports = uc.finish(frame) if uc and frame else []
        if reports:
            rep, snap, layers = reports[0], f'{run_id}.jpg', {}
            if rep['kind'] == 'heatmap':                  # pictures for the report view (server/heatmap.py)
                bg, occ, comp = draw_layers(backdrop[1], rep)
                layers = {'frame': f'{run_id}_frame.jpg'}
                cv2.imwrite(str(SNAPS / layers['frame']), bg, [cv2.IMWRITE_JPEG_QUALITY, 90])
                if occ is not None:
                    layers['occluders'] = f'{run_id}_occ.png'
                    cv2.imwrite(str(SNAPS / layers['occluders']), occ)
            else:
                comp = backdrop[1]
            cv2.imwrite(str(SNAPS / snap), comp, [cv2.IMWRITE_JPEG_QUALITY, 88])
            alert = self.store.add('alerts', {**rep, 'run_id': run_id, 'rule_id': rule['id'], 'rule_name': rule['name'],
                                              'clip_id': clip['id'], 'clip_name': clip['name'], 'snapshot': snap,
                                              'layers': layers, 'video': video, 'fps': fps, 'seen': False,
                                              'report': True})
            self.store.update('runs', run_id, status='report', alert_id=alert['id'], frames=n, progress=1.0,
                              video=video, ended=time.time())
            return
        status = ('alerted' if saved else 'no alert') if uc else 'done'
        self.store.update('runs', run_id, status=status, frames=n, progress=1.0, video=video, ended=time.time(),
                          alerts=len(saved), alert_ids=saved, alert_id=saved[0] if saved else None)
