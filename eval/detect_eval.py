"""Box-level and tracking evaluation of the detectors against human labels.

    .venv/bin/python -m eval.detect_eval [--models yolo11s yolo26s yolo26m rfdetr-small] [--sets coco forklift mot]
                                         [--limit N]   # first N images per set, for a quick try

Sets (ground truth drawn by people; none of the models was trained on them except COCO, which is their own
validation set):
  coco      COCO val2017, 5,000 photos, our 8 classes (person, bicycle, car, motorcycle, bus, truck, boat, cell phone).
            The standard benchmark: COCO mAP from pycocotools, plus precision / recall / F1.
  forklift  Roboflow forklift set (CC BY 4.0), 421 photos, people and forklifts. Forklift is not a COCO class: we
            measure how often a vehicle box (car, truck or bus) covers it, which is what the lift-zone rule relies on.
  mot       MOT17-09 (test use only), a street with walking people, 1080p, sampled at 5 frames a second like our
            runs: person detection and tracking (MOTA, IDF1, ID switches) with each detector's own tracker.

Outputs eval/detect_results.md and eval/detect_results.json. Raw detections are cached in eval/detect_cache/ so the
report can be rebuilt without running the models again (delete the cache to rerun).
"""
from __future__ import annotations
import argparse, contextlib, glob, io, json, time, warnings
import os
from pathlib import Path
import cv2
import numpy as np

warnings.filterwarnings('ignore')
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / 'detect_cache'
COCO_DIR = HERE / 'data' / 'coco'
PS = Path(os.environ.get('SENTINEL_DATASETS', Path.home() / 'Documents' / 'port-safety '))   # forklift and MOT17 sets
FORKLIFT_DIR = PS / 'zone-person' / 'data' / 'v41_raw' / 'forklift' / 'data'
MOT_DIR = PS / 'barge-intrusion' / 'data' / 'raw' / 'MOT17' / 'MOT17-09-FRCNN'

# COCO category ids of the classes Sentinel reports
OURS = {1: 'person', 2: 'bicycle', 3: 'car', 4: 'motorcycle', 6: 'bus', 8: 'truck', 9: 'boat', 77: 'cell phone'}
YOLO_TO_COCO = {0: 1, 1: 2, 2: 3, 3: 4, 5: 6, 7: 8, 8: 9, 67: 77}       # YOLO class index -> COCO category id
VEHICLES = {3, 6, 8}
MAP_CONF = 0.001          # low threshold so the precision-recall curve is complete (standard for mAP)
THRESHOLDS = (0.25, 0.4)  # detector threshold and the threshold most rules use
MODELS = ('yolo11s', 'yolo26s', 'yolo26m', 'rfdetr-small')


# ---------------------------------------------------------------------------------------------------------- models

class Model:
    """Plain detection (no tracking) for one image: [(x1, y1, x2, y2, score, coco category id)]."""

    def __init__(self, name):
        self.name, self.shape = name, {}
        if name.startswith('yolo'):
            from ultralytics import YOLO
            from detection.detector import default_device
            self.m, self.dev = YOLO(str(ROOT / 'detection' / 'models' / f'{name}.pt')), default_device()
        else:                                    # 'rfdetr-small' or 'rfdetr-small@640' (input size in px)
            import rfdetr
            base, _, px = name.partition('@')
            self.m = getattr(rfdetr, 'RFDETR' + base.split('-')[1].capitalize())()
            self.shape = {'shape': (int(px), int(px))} if px else {}

    def predict(self, bgr, conf=MAP_CONF):
        if self.name.startswith('yolo'):
            r = self.m.predict(bgr, imgsz=960, conf=conf, classes=list(YOLO_TO_COCO), device=self.dev,
                               max_det=300, verbose=False)[0]
            return [(*b, s, YOLO_TO_COCO[int(k)]) for b, s, k in
                    zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist())]
        d = self.m.predict(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), threshold=conf, include_source_image=False, **self.shape)
        return [(*b, s, int(k)) for b, s, k in zip(d.xyxy.tolist(), d.confidence.tolist(), d.class_id.tolist())
                if int(k) in OURS]

    def params(self):
        try:
            mod = self.m.model if self.name.startswith('yolo') else self.m.model.model
            return sum(p.numel() for p in mod.parameters())
        except Exception:
            return None


def tracker_for(name):
    from detection import RFDetrDetector, YoloDetector
    if name.startswith('yolo'):
        return YoloDetector(weights=ROOT / 'detection' / 'models' / f'{name}.pt')
    base, _, px = name.partition('@')
    return RFDetrDetector(base.split('-')[1], input_px=int(px) if px else None)


# ------------------------------------------------------------------------------------------------------------ sets

def coco_set(limit):
    from pycocotools.coco import COCO
    with contextlib.redirect_stdout(io.StringIO()):
        gt = COCO(str(COCO_DIR / 'annotations' / 'instances_val2017.json'))
    ids = sorted(gt.getImgIds())[:limit] if limit else sorted(gt.getImgIds())
    items = []
    for i in ids:
        info = gt.loadImgs(i)[0]
        anns = [a for a in gt.loadAnns(gt.getAnnIds(imgIds=i)) if a['category_id'] in OURS]
        items.append({'id': i, 'path': str(COCO_DIR / 'val2017' / info['file_name']),
                      'gt': [(*xywh_xyxy(a['bbox']), a['category_id'], bool(a['iscrowd'])) for a in anns]})
    return items, gt


def forklift_set(limit):
    items = []
    for f in sorted(glob.glob(str(FORKLIFT_DIR / '*' / '_annotations.coco.json'))):
        if '/valid-mini/' in f:
            continue
        j = json.load(open(f))
        names = {c['id']: c['name'].lower() for c in j['categories']}
        by = {}
        for a in j['annotations']:
            by.setdefault(a['image_id'], []).append(a)
        for im in j['images']:
            gt = []
            for a in by.get(im['id'], []):
                n = names[a['category_id']]
                if n in ('person', 'forklift'):
                    gt.append((*xywh_xyxy(a['bbox']), 1 if n == 'person' else 'forklift', False))
            items.append({'id': f"{Path(f).parent.name}/{im['file_name']}",
                          'path': str(Path(f).parent / im['file_name']), 'gt': gt})
    return items[:limit] if limit else items


def mot_frames(limit, step=6):
    """MOT17-09 frames at 5 fps. GT: class 1 with the 'consider' flag counts; people on vehicles, static people,
    distractors and reflections are ignore regions (a detection there is neither right nor wrong)."""
    rows = np.loadtxt(MOT_DIR / 'gt' / 'gt.txt', delimiter=',')
    frames = sorted(int(f) for f in set(rows[:, 0]) if (int(f) - 1) % step == 0)
    frames = frames[:limit] if limit else frames
    items = []
    for f in frames:
        r = rows[rows[:, 0] == f]
        gt = []
        for _, tid, x, y, w, h, flag, cls, vis in r:
            care = int(cls) == 1 and int(flag) == 1
            gt.append((x, y, x + w, y + h, 1, not care, int(tid), float(vis)))
        items.append({'id': f, 't': (f - 1) / 30.0, 'path': str(MOT_DIR / 'img1' / f'{f:06d}.jpg'), 'gt': gt})
    return items


def xywh_xyxy(b):
    return b[0], b[1], b[0] + b[2], b[1] + b[3]


# --------------------------------------------------------------------------------------------------------- running

def run_images(model_name, set_name, items):
    """Cached raw detections and per-image inference time for one model on one set."""
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f'{set_name}_{model_name}_{len(items)}.json'
    if path.exists():
        return json.load(open(path))
    m = Model(model_name)
    for it in items[:3]:
        m.predict(cv2.imread(it['path']))          # warm-up
    dets, ms = {}, []
    for k, it in enumerate(items):
        img = cv2.imread(it['path'])
        t0 = time.perf_counter()
        dets[str(it['id'])] = m.predict(img)
        ms.append((time.perf_counter() - t0) * 1000)
        if k % 250 == 0:
            print(f'  {model_name} {set_name} {k}/{len(items)}', flush=True)
    out = {'dets': dets, 'ms': ms, 'params': m.params()}
    json.dump(out, open(path, 'w'))
    return out


def run_tracking(model_name, items):
    path = CACHE / f'mottrack_{model_name}_{len(items)}.json'
    if path.exists():
        return json.load(open(path))
    det, out = tracker_for(model_name), {}
    for it in items:
        f = det.detect(cv2.imread(it['path']), it['t'])
        out[str(it['id'])] = [(*o['box'], o['conf'], o['id']) for o in f['objects'] if o['cls'] == 'person']
    json.dump(out, open(path, 'w'))
    return out


# --------------------------------------------------------------------------------------------------------- scoring

def iou_matrix(a, b):
    if not len(a) or not len(b):
        return np.zeros((len(a), len(b)))
    a = np.array([list(x[:4]) for x in a], float)
    b = np.array([list(x[:4]) for x in b], float)
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda z: (z[:, 2] - z[:, 0]) * (z[:, 3] - z[:, 1])
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def match_counts(items, dets, cls, thr, iou_t=0.5):
    """TP, FP, FN for one class at one confidence threshold. Detections that match an ignore box are dropped."""
    tp = fp = fn = 0
    for it in items:
        g = [x for x in it['gt'] if x[4] == cls]
        care = [x for x in g if not x[5]]
        ign = [x for x in g if x[5]]
        d = sorted([x for x in dets.get(str(it['id']), []) if x[5] == cls and x[4] >= thr], key=lambda x: -x[4])
        used = set()
        M = iou_matrix(d, care)
        I = iou_matrix(d, ign)
        for i in range(len(d)):
            best, j = 0, -1
            for jj in range(len(care)):
                if jj not in used and M[i, jj] > best:
                    best, j = M[i, jj], jj
            if best >= iou_t:
                used.add(j); tp += 1
            elif len(ign) and I[i].max() >= iou_t:
                continue
            else:
                fp += 1
        fn += len(care) - len(used)
    return tp, fp, fn


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def best_f1(items, dets, cls):
    best = (0, 0, 0, 0)
    for thr in np.arange(0.05, 0.96, 0.05):
        p, r, f = prf(*match_counts(items, dets, cls, thr))
        if f > best[0]:
            best = (f, thr, p, r)
    return best


def coco_map(gt, dets, img_ids, cats):
    """pycocotools COCOeval restricted to `cats`. Returns the 12 summary numbers and per-class AP / AP50."""
    from pycocotools.cocoeval import COCOeval
    res = [{'image_id': int(i), 'category_id': int(c), 'bbox': [x1, y1, x2 - x1, y2 - y1], 'score': s}
           for i in img_ids for x1, y1, x2, y2, s, c in dets.get(str(i), []) if c in cats]
    if not res:
        return None
    with contextlib.redirect_stdout(io.StringIO()):
        dt = gt.loadRes(res)
        E = COCOeval(gt, dt, 'bbox')
        E.params.imgIds, E.params.catIds = list(img_ids), sorted(cats)
        E.evaluate(); E.accumulate(); E.summarize()
    names = ['AP', 'AP50', 'AP75', 'AP_small', 'AP_medium', 'AP_large', 'AR1', 'AR10', 'AR100', 'AR_small',
             'AR_medium', 'AR_large']
    out = dict(zip(names, [float(v) for v in E.stats]))
    prec = E.eval['precision']                     # [IoU thresholds, recall, class, area, max dets]
    per = {}
    for k, c in enumerate(sorted(cats)):
        p = prec[:, :, k, 0, 2]
        p50 = prec[0, :, k, 0, 2]
        per[OURS[c]] = {'AP': float(p[p > -1].mean()) if (p > -1).any() else None,
                        'AP50': float(p50[p50 > -1].mean()) if (p50 > -1).any() else None,
                        'gt': len(gt.getAnnIds(imgIds=list(img_ids), catIds=[c], iscrowd=False))}
    out['per_class'] = per
    return out


def to_coco(items, cls_names):
    """Build an in-memory COCO ground truth from our item list (for AP on the non-COCO sets)."""
    from pycocotools.coco import COCO
    imgs, anns, aid = [], [], 1
    for n, it in enumerate(items):
        h, w = cv2.imread(it['path']).shape[:2]
        imgs.append({'id': n + 1, 'width': w, 'height': h})
        for x in it['gt']:
            if not isinstance(x[4], int):
                continue
            anns.append({'id': aid, 'image_id': n + 1, 'category_id': x[4], 'bbox': [x[0], x[1], x[2] - x[0], x[3] - x[1]],
                         'area': (x[2] - x[0]) * (x[3] - x[1]), 'iscrowd': int(x[5])})
            aid += 1
    gt = COCO()
    gt.dataset = {'images': imgs, 'annotations': anns, 'categories': [{'id': c, 'name': OURS[c]} for c in cls_names]}
    with contextlib.redirect_stdout(io.StringIO()):
        gt.createIndex()
    return gt


def forklift_cover(items, dets, thr):
    """Share of forklifts covered by a vehicle box (car, truck, bus) at IoU >= 0.5, and the class it got."""
    hit, total, got = 0, 0, {}
    for it in items:
        fl = [x for x in it['gt'] if x[4] == 'forklift']
        veh = [x for x in dets.get(str(it['id']), []) if x[5] in VEHICLES and x[4] >= thr]
        M = iou_matrix(fl, veh)
        for i in range(len(fl)):
            total += 1
            if len(veh) and M[i].max() >= 0.5:
                hit += 1
                c = OURS[veh[int(M[i].argmax())][5]]
                got[c] = got.get(c, 0) + 1
    return hit / max(1, total), total, got


def mot_scores(items, tracks):
    import motmetrics as mm
    acc = mm.MOTAccumulator(auto_id=True)
    for it in items:
        care = [x for x in it['gt'] if not x[5]]
        ign = [x for x in it['gt'] if x[5]]
        hyp = tracks.get(str(it['id']), [])
        if ign and hyp:                              # drop hypotheses sitting on ignore regions (MOTChallenge rule)
            I = iou_matrix(hyp, ign)
            hyp = [h for h, row in zip(hyp, I) if row.max() < 0.5]
        D = 1 - iou_matrix(care, hyp)
        D[D > 0.5] = np.nan
        acc.update([int(x[6]) for x in care], [int(h[5]) for h in hyp], D)
    mh = mm.metrics.create()
    names = ['mota', 'motp', 'idf1', 'idp', 'idr', 'num_switches', 'num_fragmentations', 'mostly_tracked',
             'partially_tracked', 'mostly_lost', 'precision', 'recall', 'num_unique_objects']
    s = mh.compute(acc, metrics=names, name='x')
    out = {k: float(s[k].iloc[0]) for k in names}
    out['motp_iou'] = 1 - out.pop('motp')
    return out


def mot_visibility_recall(items, dets, thr=0.25):
    out = {}
    for lo, hi, name in ((0, 0.25, 'under 25% visible'), (0.25, 0.5, '25–50%'), (0.5, 1.01, 'over 50% visible')):
        hit = tot = 0
        for it in items:
            care = [x for x in it['gt'] if not x[5] and lo <= x[7] < hi]
            d = [x for x in dets.get(str(it['id']), []) if x[5] == 1 and x[4] >= thr]
            M = iou_matrix(care, d)
            tot += len(care)
            hit += int((M.max(axis=1) >= 0.5).sum()) if len(d) and len(care) else 0
        out[name] = (hit / tot if tot else None, tot)
    return out


# ------------------------------------------------------------------ loose matching and foot point (what rules use)

HEIGHT_BINS = ((0, 50, 'under 50 px tall'), (50, 150, '50–150 px'), (150, 1e9, 'over 150 px'))


def _greedy(pairs):
    """One-to-one assignment from (cost, gt index, det index), cheapest first."""
    used_g, used_d, out = set(), set(), []
    for c, j, i in sorted(pairs):
        if j not in used_g and i not in used_d:
            used_g.add(j); used_d.add(i); out.append((j, i))
    return out


def _inside(pt, box):
    return box[0] <= pt[0] <= box[2] and box[1] <= pt[1] <= box[3]


def loose_metrics(items, dets, gt_cls, det_cls, thr=0.4):
    """Recall at IoU 0.5 / 0.3 / centre-inside-box, centre-inside precision, and foot-point error.

    gt_cls / det_cls are sets; a detection of any class in det_cls can match a box of any class in gt_cls
    (e.g. a forklift found as a truck). The foot point is the bottom-centre of the box, the point the zone,
    walkway, line and stop-line rules test. Foot error = distance between predicted and labelled foot points,
    measured over pairs matched by centre-inside, divided by the labelled box height."""
    hit = {'iou50': 0, 'iou30': 0, 'centre': 0}
    bins = {b[2]: {'n': 0, 'iou50': 0, 'centre': 0} for b in HEIGHT_BINS}
    total = fp = n_det = 0
    err_rel, err_px = [], []
    for it in items:
        g = [x for x in it['gt'] if x[4] in gt_cls]
        care = [x for x in g if not x[5]]
        ign = [x for x in g if x[5]]
        d = [x for x in dets.get(str(it['id']), []) if x[5] in det_cls and x[4] >= thr]
        total += len(care)
        M = iou_matrix(care, d)
        for key, t in (('iou50', 0.5), ('iou30', 0.3)):
            m = _greedy([(-M[j, i], j, i) for j in range(len(care)) for i in range(len(d)) if M[j, i] >= t])
            hit[key] += len(m)
            if key == 'iou50':
                m50 = {j for j, _ in m}
        cpairs = []
        for j, gb in enumerate(care):
            gw, gh = gb[2] - gb[0], gb[3] - gb[1]
            for i, db in enumerate(d):
                c = ((db[0] + db[2]) / 2, (db[1] + db[3]) / 2)
                if _inside(c, gb):
                    dist = np.hypot((c[0] - (gb[0] + gb[2]) / 2) / gw, (c[1] - (gb[1] + gb[3]) / 2) / gh)
                    cpairs.append((dist, j, i))
        cm = _greedy(cpairs)
        hit['centre'] += len(cm)
        matched_d = {i for _, i in cm}
        for i, db in enumerate(d):                   # precision: unmatched boxes are false unless on an ignore region
            if i in matched_d:
                continue
            c = ((db[0] + db[2]) / 2, (db[1] + db[3]) / 2)
            if not any(_inside(c, b) for b in ign):
                fp += 1
        n_det += len(d) - sum(1 for i, db in enumerate(d) if i not in matched_d
                              and any(_inside(((db[0] + db[2]) / 2, (db[1] + db[3]) / 2), b) for b in ign))
        cm_g = {j for j, _ in cm}
        for j, gb in enumerate(care):
            h = gb[3] - gb[1]
            for lo, hi, name in HEIGHT_BINS:
                if lo <= h < hi:
                    bins[name]['n'] += 1
                    bins[name]['iou50'] += j in m50
                    bins[name]['centre'] += j in cm_g
        for j, i in cm:
            gb, db = care[j], d[i]
            e = np.hypot((db[0] + db[2]) / 2 - (gb[0] + gb[2]) / 2, db[3] - gb[3])
            err_px.append(e); err_rel.append(e / max(1.0, gb[3] - gb[1]))
    er = np.array(err_rel) if err_rel else np.array([np.nan])
    return {'boxes': total,
            'recall': {k: v / total if total else None for k, v in hit.items()},
            'precision_centre': (n_det - fp) / n_det if n_det else None,
            'foot_rel_median': float(np.median(er)), 'foot_rel_p90': float(np.percentile(er, 90)),
            'foot_within_10pct': float((er <= 0.10).mean()), 'foot_within_25pct': float((er <= 0.25).mean()),
            'foot_px_median': float(np.median(err_px)) if err_px else None,
            'by_height': {k: {'n': v['n'], 'iou50': v['iou50'] / v['n'] if v['n'] else None,
                              'centre': v['centre'] / v['n'] if v['n'] else None} for k, v in bins.items()}}


# ---------------------------------------------------------------------------------------------------------- report

def pct(v):
    return '—' if v is None else f'{100 * v:.1f}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', nargs='+', default=list(MODELS))
    ap.add_argument('--sets', nargs='+', default=['coco', 'forklift', 'mot'])
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    R = {'models': a.models, 'sets': {}}

    if 'coco' in a.sets:
        items, gt = coco_set(a.limit)
        ids = [it['id'] for it in items]
        R['sets']['coco'] = {'images': len(items)}
        for m in a.models:
            print(f'COCO {m}', flush=True)
            run = run_images(m, 'coco', items)
            r = {'map': coco_map(gt, run['dets'], ids, set(OURS)), 'ms': float(np.median(run['ms'])),
                 'params': run['params'], 'prf': {}, 'best_f1': {}}
            for thr in THRESHOLDS:
                tot = np.array([match_counts(items, run['dets'], c, thr) for c in OURS]).sum(axis=0)
                r['prf'][str(thr)] = {'all': prf(*tot), 'fp_per_image': float(tot[1] / len(items)),
                                      **{OURS[c]: prf(*match_counts(items, run['dets'], c, thr)) for c in OURS}}
            for c in (1, 3, 8):
                r['best_f1'][OURS[c]] = best_f1(items, run['dets'], c)
            r['loose'] = {'person': loose_metrics(items, run['dets'], {1}, {1}),
                          'vehicle': loose_metrics(items, run['dets'], VEHICLES, VEHICLES)}
            R['sets']['coco'][m] = r

    if 'forklift' in a.sets:
        items = forklift_set(a.limit)
        gt = to_coco(items, [1])
        R['sets']['forklift'] = {'images': len(items),
                                 'people': sum(1 for it in items for x in it['gt'] if x[4] == 1),
                                 'forklifts': sum(1 for it in items for x in it['gt'] if x[4] == 'forklift')}
        idmap = {str(it['id']): n + 1 for n, it in enumerate(items)}
        for m in a.models:
            print(f'forklift {m}', flush=True)
            run = run_images(m, 'forklift', items)
            dets_n = {str(idmap[k]): v for k, v in run['dets'].items()}
            mp = coco_map(gt, dets_n, list(range(1, len(items) + 1)), {1})
            R['sets']['forklift'][m] = {
                'person_AP': mp['AP'], 'person_AP50': mp['AP50'],
                'person_prf': {str(t): prf(*match_counts(items, run['dets'], 1, t)) for t in THRESHOLDS},
                'forklift_as_vehicle': {str(t): forklift_cover(items, run['dets'], t) for t in THRESHOLDS},
                'loose': {'person': loose_metrics(items, run['dets'], {1}, {1}),
                          'forklift': loose_metrics(items, run['dets'], {'forklift'}, VEHICLES)},
                'ms': float(np.median(run['ms']))}

    if 'mot' in a.sets:
        items = mot_frames(a.limit)
        gt = to_coco(items, [1])
        R['sets']['mot'] = {'frames': len(items), 'people': sum(1 for it in items for x in it['gt'] if not x[5])}
        idmap = {str(it['id']): n + 1 for n, it in enumerate(items)}
        for m in a.models:
            print(f'MOT17-09 {m}', flush=True)
            run = run_images(m, 'mot', items)
            dets_n = {str(idmap[k]): v for k, v in run['dets'].items()}
            mp = coco_map(gt, dets_n, list(range(1, len(items) + 1)), {1})
            tracks = run_tracking(m, items)
            R['sets']['mot'][m] = {
                'person_AP': mp['AP'], 'person_AP50': mp['AP50'],
                'person_prf': {str(t): prf(*match_counts(items, run['dets'], 1, t)) for t in THRESHOLDS},
                'recall_by_visibility': mot_visibility_recall(items, run['dets']),
                'loose': {'person': loose_metrics(items, run['dets'], {1}, {1})},
                'tracking': mot_scores(items, tracks), 'ms': float(np.median(run['ms']))}

    json.dump(R, open(HERE / 'detect_results.json', 'w'), indent=1, default=float)
    write_md(R)
    print('wrote eval/detect_results.md')


def write_md(R):
    M, S, L = R['models'], R['sets'], []
    L.append('# Detector evaluation against human labels\n')
    L.append(f'Written by `eval/detect_eval.py` on {time.strftime("%d %b %Y")}. YOLO models at imgsz 960 (as Sentinel '
             'runs them), RF-DETR at its own resolution. Numbers are percentages unless marked.\n')
    if 'coco' in S:
        c = S['coco']
        L.append(f"## COCO val2017 ({c['images']} photos, our 8 classes)\n")
        L.append('| Model | mAP50-95 | mAP50 | mAP75 | AP small | AP medium | AP large | AR100 | P @0.25 | R @0.25 | F1 @0.25 | '
                 'P @0.4 | R @0.4 | F1 @0.4 | false boxes / photo @0.25 | ms / photo | params (M) |')
        L.append('|' + '---|' * 17)
        for m in M:
            r = c[m]; mp = r['map']; a25 = r['prf']['0.25']['all']; a40 = r['prf']['0.4']['all']
            L.append(f"| {m} | {pct(mp['AP'])} | {pct(mp['AP50'])} | {pct(mp['AP75'])} | {pct(mp['AP_small'])} | "
                     f"{pct(mp['AP_medium'])} | {pct(mp['AP_large'])} | {pct(mp['AR100'])} | {pct(a25[0])} | {pct(a25[1])} | "
                     f"{pct(a25[2])} | {pct(a40[0])} | {pct(a40[1])} | {pct(a40[2])} | {r['prf']['0.25']['fp_per_image']:.2f} | "
                     f"{r['ms']:.1f} | {(r['params'] or 0) / 1e6:.1f} |")
        L.append('\nPer class, mAP50-95 / mAP50 (boxes in the set):\n')
        L.append('| Class | boxes | ' + ' | '.join(M) + ' |')
        L.append('|---|---|' + '---|' * len(M))
        for cname in OURS.values():
            n = c[M[0]]['map']['per_class'][cname]['gt']
            L.append(f'| {cname} | {n} | ' + ' | '.join(
                f"{pct(c[m]['map']['per_class'][cname]['AP'])} / {pct(c[m]['map']['per_class'][cname]['AP50'])}" for m in M) + ' |')
        L.append('\nPer class, precision / recall / F1 at confidence 0.4 (the threshold most rules use), IoU 0.5:\n')
        L.append('| Class | ' + ' | '.join(M) + ' |')
        L.append('|---|' + '---|' * len(M))
        for cname in OURS.values():
            L.append(f'| {cname} | ' + ' | '.join('{} / {} / {}'.format(*map(pct, c[m]['prf']['0.4'][cname])) for m in M) + ' |')
        L.append('\nBest F1 and the confidence threshold that gives it:\n')
        L.append('| Class | ' + ' | '.join(M) + ' |')
        L.append('|---|' + '---|' * len(M))
        for cname in ('person', 'car', 'truck'):
            L.append(f'| {cname} | ' + ' | '.join(
                f"{pct(c[m]['best_f1'][cname][0])} at {c[m]['best_f1'][cname][1]:.2f}" for m in M) + ' |')
        L.append('')
    if 'forklift' in S:
        f = S['forklift']
        L.append(f"## Forklift set ({f['images']} photos, {f['people']} people, {f['forklifts']} forklifts)\n")
        L.append('Forklift is not a COCO class; "covered" = a car, truck or bus box overlaps it by IoU 0.5 or more.\n')
        L.append('| Model | person mAP50-95 | person mAP50 | person P / R / F1 @0.4 | forklifts covered @0.25 | '
                 'forklifts covered @0.4 | labelled as |')
        L.append('|---|---|---|---|---|---|---|')
        for m in M:
            r = f[m]; c25, c40 = r['forklift_as_vehicle']['0.25'], r['forklift_as_vehicle']['0.4']
            L.append(f"| {m} | {pct(r['person_AP'])} | {pct(r['person_AP50'])} | "
                     + '{} / {} / {}'.format(*map(pct, r['person_prf']['0.4']))
                     + f" | {pct(c25[0])} | {pct(c40[0])} | {', '.join(f'{k} {v}' for k, v in sorted(c25[2].items(), key=lambda x: -x[1]))} |")
        L.append('')
    if 'mot' in S:
        t = S['mot']
        L.append(f"## MOT17-09 street ({t['frames']} frames at 5 fps, {t['people']} person boxes)\n")
        L.append('Detection (people):\n')
        L.append('| Model | mAP50-95 | mAP50 | P / R / F1 @0.25 | P / R / F1 @0.4 | recall, under 25% visible | 25–50% | over 50% |')
        L.append('|---|---|---|---|---|---|---|---|')
        for m in M:
            r = t[m]; v = r['recall_by_visibility']
            L.append(f"| {m} | {pct(r['person_AP'])} | {pct(r['person_AP50'])} | "
                     + '{} / {} / {}'.format(*map(pct, r['person_prf']['0.25'])) + ' | '
                     + '{} / {} / {}'.format(*map(pct, r['person_prf']['0.4'])) + ' | '
                     + ' | '.join(pct(v[k][0]) for k in ('under 25% visible', '25–50%', 'over 50% visible')) + ' |')
        L.append('\nTracking, with the tracker each detector runs with in Sentinel (YOLO: Ultralytics ByteTrack; '
                 'RF-DETR: Roboflow trackers ByteTrack), same settings:\n')
        L.append('| Model | MOTA | IDF1 | ID precision | ID recall | ID switches | fragmentations | mostly tracked | '
                 'mostly lost | people |')
        L.append('|---|---|---|---|---|---|---|---|---|---|')
        for m in M:
            k = t[m]['tracking']
            L.append(f"| {m} | {pct(k['mota'])} | {pct(k['idf1'])} | {pct(k['idp'])} | {pct(k['idr'])} | "
                     f"{int(k['num_switches'])} | {int(k['num_fragmentations'])} | {int(k['mostly_tracked'])} | "
                     f"{int(k['mostly_lost'])} | {int(k['num_unique_objects'])} |")
        L.append('')
    loose_rows = [(sn, grp, label) for sn, grp, label in (
        ('coco', 'person', 'COCO people'), ('coco', 'vehicle', 'COCO cars, trucks, buses'),
        ('forklift', 'person', 'Forklift set, people'), ('forklift', 'forklift', 'Forklift set, forklifts (any vehicle box)'),
        ('mot', 'person', 'MOT17-09 people')) if sn in S and 'loose' in S[sn][M[0]]]
    if loose_rows:
        L.append('## Loose matching and foot point (confidence 0.4)\n')
        L.append('IoU 0.5 is the standard match. IoU 0.3 and "centre inside" (the predicted box centre falls inside the '
                 'labelled box) forgive boxes that are found but drawn a little off. The foot point is the bottom-centre of '
                 'the box, the point the zone, walkway, line and stop-line rules test; its error is measured on the '
                 'centre-inside pairs, as a share of the labelled box height (and in pixels).\n')
        for sn, grp, label in loose_rows:
            L.append(f'**{label}** ({S[sn][M[0]]["loose"][grp]["boxes"]} labelled boxes)\n')
            L.append('| Model | recall IoU 0.5 | recall IoU 0.3 | recall centre-inside | precision centre-inside | '
                     'foot error median | foot error p90 | feet within 10% of height | within 25% | foot error median px |')
            L.append('|---|---|---|---|---|---|---|---|---|---|')
            for m in M:
                k = S[sn][m]['loose'][grp]
                L.append(f"| {m} | {pct(k['recall']['iou50'])} | {pct(k['recall']['iou30'])} | {pct(k['recall']['centre'])} | "
                         f"{pct(k['precision_centre'])} | {pct(k['foot_rel_median'])}% | {pct(k['foot_rel_p90'])}% | "
                         f"{pct(k['foot_within_10pct'])} | {pct(k['foot_within_25pct'])} | {k['foot_px_median']:.1f} |")
            L.append('')
            L.append('Recall by labelled height, IoU 0.5 → centre-inside:\n')
            L.append('| Model | ' + ' | '.join(f'{b[2]} ({S[sn][M[0]]["loose"][grp]["by_height"][b[2]]["n"]})' for b in HEIGHT_BINS) + ' |')
            L.append('|---|' + '---|' * len(HEIGHT_BINS))
            for m in M:
                bh = S[sn][m]['loose'][grp]['by_height']
                L.append(f'| {m} | ' + ' | '.join(f"{pct(bh[b[2]]['iou50'])} → {pct(bh[b[2]]['centre'])}" for b in HEIGHT_BINS) + ' |')
            L.append('')
    (HERE / 'detect_results.md').write_text('\n'.join(L))


if __name__ == '__main__':
    main()
