"""Build the pool of things a person has to look at to score every model against what is really in each picture.

For each data set, across all six models at once:
  box     a confident box (>= thr) with no label under it, from any model. Boxes from different models on the same
          thing (IoU >= 0.5) are one item. Question: is it a real object of its group (ok), a second box on something
          that already has a box or label (dup), or nothing (fp)?
  faint   a low-confidence box (faint_lo..thr) from any model that sits where there is no label (ignore regions
          included) and no confident box from any model. These are the candidates for objects that every model missed
          and the labels left out. Same question.
  label   a label that at least one model missed. Question: is it a real object (miss) or a bad label (bad)?

Items keep the model boxes they cover, so a verdict on one item can be turned into per-model marks.
A seeded random sample can be drawn per kind (used for COCO, where checking everything is too much).

Writes eval/review/pool/{set}.json. Run after eval/detected_eval.py:
  PYTHONPATH=. .venv/bin/python -m eval.verify_pool [--sets coco forklift mot] [--sample coco=600]
"""
import argparse
import json
import random
from pathlib import Path

from eval.detect_eval import OURS, iou_matrix, run_images
from eval.detected_eval import GROUPS, LOADERS, centre, inside, same_object

HERE = Path(__file__).resolve().parent
POOL = HERE / 'review' / 'pool'
MODELS = ['rfdetr-small', 'rfdetr-small@640', 'rfdetr-small@768', 'yolo26m', 'yolo26s', 'yolo11s']


def iou(a, b):
    return float(iou_matrix([a], [b])[0, 0])


def group_of(cls, groups, side):
    for g, (gc, dc) in groups.items():
        if cls in (gc if side == 'gt' else dc):
            return g
    return None


def build(set_name, thr=0.4, faint_lo=0.1):
    items = LOADERS[set_name]()
    groups = GROUPS[set_name]
    data = {m: {im['id']: im for im in json.load(open(HERE / 'review' / 'data' / f'{set_name}__{m}.json'))['images']}
            for m in MODELS}
    raw = {m: run_images(m, set_name, items)['dets'] for m in MODELS}
    out = []
    for it in items:
        iid = str(it['id'])
        gt = [(list(map(float, x[:4])), group_of(x[4], groups, 'gt'), bool(x[5])) for x in it['gt']]
        gt = [g for g in gt if g[1]]
        boxes, labels, faint = [], {}, []
        confident = []                                  # every confident box of every model, for the faint test
        for m in MODELS:
            im = data[m].get(iid)
            if not im:
                continue
            for k, d in enumerate(im['dets']):
                confident.append((d['box'], d['group']))
                if d['status'] not in ('false', 'duplicate'):
                    continue
                for b in boxes:
                    if b['group'] == d['group'] and iou(b['box'], d['box']) >= 0.5:
                        b['members'].append([m, k]); b['score'] = max(b['score'], d['score']); break
                else:
                    boxes.append({'kind': 'box', 'box': d['box'], 'group': d['group'], 'cls': d['cls'],
                                  'score': d['score'], 'members': [[m, k]]})
            for k, g in enumerate(im['gt']):
                if g['status'] == 'missed':
                    L = labels.setdefault(k, {'kind': 'label', 'box': g['box'], 'group': g['group'], 'cls': g['cls'],
                                              'gt': k, 'missed_by': []})
                    L['missed_by'].append(m)
        for m in MODELS:
            for d in raw[m].get(iid, []):
                if not (faint_lo <= d[4] < thr):
                    continue
                g = group_of(d[5], groups, 'det')
                if not g:
                    continue
                b = [float(v) for v in d[:4]]
                if any(gg == g and (same_object(gb, b, iou(gb, b)) or (ig and inside(centre(b), gb)))
                       for gb, gg, ig in gt):
                    continue
                if any(cg == g and same_object(cb, b, iou(cb, b)) for cb, cg in confident):
                    continue
                for f in faint:
                    if f['group'] == g and iou(f['box'], b) >= 0.5:
                        f['models'] = sorted(set(f['models']) | {m}); f['score'] = max(f['score'], round(d[4], 3))
                        break
                else:
                    faint.append({'kind': 'faint', 'box': [round(v, 1) for v in b], 'group': g,
                                  'cls': OURS.get(d[5], str(d[5])), 'score': round(d[4], 3), 'models': [m]})
        path = next((data[m][iid]['path'] for m in MODELS if iid in data[m]), it['path'])
        for x in boxes + list(labels.values()) + faint:
            x['img'] = iid; x['path'] = path
            out.append(x)
    for n, x in enumerate(out):
        x['n'] = n
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sets', nargs='+', default=['forklift', 'mot', 'coco'])
    ap.add_argument('--sample', nargs='*', default=['coco=600'], help='set=N: draw N of each kind at random')
    ap.add_argument('--faint', type=float, default=0.1)
    a = ap.parse_args()
    sample = {k: int(v) for k, v in (s.split('=') for s in a.sample)}
    POOL.mkdir(parents=True, exist_ok=True)
    for s in a.sets:
        pool = build(s, faint_lo=a.faint)
        kinds = {k: [x for x in pool if x['kind'] == k] for k in ('box', 'label', 'faint')}
        info = {k: len(v) for k, v in kinds.items()}
        if s in sample:
            rnd = random.Random(20261230)
            for k, v in kinds.items():
                for x in rnd.sample(v, min(sample[s], len(v))):
                    x['sampled'] = True
        json.dump({'set': s, 'models': MODELS, 'counts': info, 'sample': sample.get(s), 'items': pool},
                  open(POOL / f'{s}.json', 'w'))
        print(s, info, 'sampled', sample.get(s, 'all'))


if __name__ == '__main__':
    main()
