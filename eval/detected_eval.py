"""Detected-or-not scoring: did the model find each labelled object, and is each detection a real object?

A detection counts as finding a labelled object of its group when they plainly mark the same thing:
  IoU >= 0.3, or the detection's centre lies inside the labelled box AND the labelled box's centre lies inside the
  detection (both boxes sit on each other, whatever their exact size).
Each labelled object can be found once; a second box on it is a duplicate and counts as a false detection.
Box tightness does not matter beyond that. Detections on ignore regions (COCO crowds, MOT17 distractors) are dropped.

Groups follow how the rules use the classes: a "truck" box on a labelled car still counts as a found vehicle, and on
the forklift set any car / truck / bus box on a forklift counts as finding it.

Uses the cached detections from eval/detect_eval.py (run that first). Writes
  eval/detected_results.md / .json                  the scores
  eval/review/data/{set}__{model}.json              every image with its boxes, for the review site (eval/review/)

Run:  PYTHONPATH=. .venv/bin/python -m eval.detected_eval [--models ...] [--sets coco forklift mot] [--thr 0.4]
"""
import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

from eval.paths import rel, resolve
from eval.detect_eval import (MODELS, OURS, VEHICLES, coco_set, forklift_set, iou_matrix, mot_frames, prf,
                              run_images)

HERE = Path(__file__).resolve().parent
REVIEW = HERE / 'review' / 'data'
SIZES = {}

GROUPS = {   # set -> group -> (labelled classes, detected classes)
    'coco': {'person': ({1}, {1}), 'vehicle': (VEHICLES, VEHICLES), 'motorcycle': ({4}, {4}),
             'bicycle': ({2}, {2}), 'boat': ({9}, {9}), 'cell phone': ({77}, {77})},
    'forklift': {'person': ({1}, {1}), 'forklift': ({'forklift'}, VEHICLES)},
    'mot': {'person': ({1}, {1})},
}
LOADERS = {'coco': lambda: coco_set(0)[0], 'forklift': lambda: forklift_set(0), 'mot': lambda: mot_frames(0)}


def centre(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def inside(p, b):
    return b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]


def same_object(g, d, iou):
    return iou >= 0.3 or (inside(centre(d), g) and inside(centre(g), d))


def score_image(gt, dets, groups, thr):
    """Returns per-box status. gt rows get 'found' / 'missed' / 'ignore'; detections 'hit' / 'false' / 'duplicate'
    / 'on ignore'. Each row also carries its group name and, for hits, the index of the labelled box it found."""
    g_out = [None] * len(gt)
    d_out = []
    for gname, (gcls, dcls) in groups.items():
        gi = [k for k, x in enumerate(gt) if x[4] in gcls]
        care = [k for k in gi if not gt[k][5]]
        ign = [k for k in gi if gt[k][5]]
        di = [k for k, x in enumerate(dets) if x[5] in dcls and x[4] >= thr]
        if not di and not care:
            for k in ign:
                g_out[k] = {'group': gname, 'status': 'ignore'}
            continue
        M = iou_matrix([gt[k] for k in care], [dets[k] for k in di])
        pairs = sorted(((-M[a, b], a, b) for a in range(len(care)) for b in range(len(di))
                        if same_object(gt[care[a]], dets[di[b]], M[a, b])), key=lambda p: (p[0], -dets[di[p[2]]][4]))
        ug, ud, match = set(), set(), {}
        for _, a, b in pairs:
            if a not in ug and b not in ud:
                ug.add(a); ud.add(b); match[b] = a
        for a, k in enumerate(care):
            g_out[k] = {'group': gname, 'status': 'found' if a in ug else 'missed'}
        for k in ign:
            g_out[k] = {'group': gname, 'status': 'ignore'}
        for b, k in enumerate(di):
            d = dets[k]
            if b in match:
                st, m = 'hit', care[match[b]]
            else:
                m = None
                if any(inside(centre(d), gt[j]) for j in ign):
                    st = 'on ignore'
                elif any(same_object(gt[care[a]], d, M[a, b]) for a in range(len(care))):
                    st = 'duplicate'
                else:
                    st = 'false'
            d_out.append({'box': [round(float(v), 1) for v in d[:4]], 'score': round(float(d[4]), 3),
                          'cls': OURS.get(d[5], str(d[5])), 'group': gname, 'status': st, 'match': m})
    return g_out, d_out


def evaluate(set_name, model, items, thr):
    run = run_images(model, set_name, items)
    groups = GROUPS[set_name]
    tot = {g: [0, 0, 0, 0] for g in groups}   # found, missed, false, duplicate
    images = []
    for it in items:
        dets = run['dets'].get(str(it['id']), [])
        g_out, d_out = score_image(it['gt'], dets, groups, thr)
        gt_rows = []
        for x, s in zip(it['gt'], g_out):
            if s is None:
                continue
            gt_rows.append({'box': [round(float(v), 1) for v in x[:4]],
                            'cls': x[4] if isinstance(x[4], str) else OURS[x[4]], **s})
            if s['status'] in ('found', 'missed'):
                tot[s['group']][0 if s['status'] == 'found' else 1] += 1
        # the gt index in d_out refers to it['gt']; re-point it at gt_rows
        remap = {}
        n = 0
        for k, s in enumerate(g_out):
            if s is not None:
                remap[k] = n; n += 1
        for d in d_out:
            d['match'] = remap.get(d['match']) if d['match'] is not None else None
            if d['status'] == 'false':
                tot[d['group']][2] += 1
            elif d['status'] == 'duplicate':
                tot[d['group']][3] += 1
        if gt_rows or d_out:
            images.append({'id': str(it['id']), 'path': rel(it['path']), 'gt': gt_rows, 'dets': d_out})
    for im in images:                                  # image size for the site, read once per path
        if im['path'] not in SIZES:
            SIZES[im['path']] = cv2.imread(str(resolve(im['path']))).shape[:2]
        im['h'], im['w'] = SIZES[im['path']]
    scores = {}
    for g, (f, m, fp, dup) in tot.items():
        p, r, f1 = prf(f, fp + dup, m)
        scores[g] = {'found': f, 'missed': m, 'false': fp, 'duplicate': dup, 'precision': p, 'recall': r, 'f1': f1}
    allv = np.array(list(tot.values())).sum(axis=0)
    p, r, f1 = prf(allv[0], allv[2] + allv[3], allv[1])
    scores['all'] = {'found': int(allv[0]), 'missed': int(allv[1]), 'false': int(allv[2]), 'duplicate': int(allv[3]),
                     'precision': p, 'recall': r, 'f1': f1}
    REVIEW.mkdir(parents=True, exist_ok=True)
    json.dump({'set': set_name, 'model': model, 'thr': thr, 'groups': list(groups), 'scores': scores,
               'images': images}, open(REVIEW / f'{set_name}__{model}.json', 'w'))
    return scores


def pct(v):
    return '—' if v is None else f'{100 * v:.1f}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', nargs='+', default=list(MODELS))
    ap.add_argument('--sets', nargs='+', default=['coco', 'forklift', 'mot'])
    ap.add_argument('--thr', type=float, default=0.4)
    a = ap.parse_args()
    R = {'thr': a.thr, 'models': a.models, 'sets': {}}
    for s in a.sets:
        items = LOADERS[s]()
        R['sets'][s] = {}
        for m in a.models:
            print(s, m, flush=True)
            R['sets'][s][m] = evaluate(s, m, items, a.thr)
    json.dump(R, open(HERE / 'detected_results.json', 'w'), indent=1, default=float)
    L = ['# Detected-or-not scores\n',
         f'Written by `eval/detected_eval.py` on {time.strftime("%d %b %Y")}, confidence {a.thr}. An object counts as found '
         'when a detection plainly sits on it (IoU 0.3, or each box\'s centre inside the other); box tightness is '
         'otherwise ignored. A second box on a found object is a duplicate and counts as false. Precision / recall / F1 '
         'in percent; then found · missed · false · duplicate counts. Check the boxes with the review site '
         '(`eval/review/`).\n']
    names = {'coco': 'COCO val2017', 'forklift': 'Forklift set', 'mot': 'MOT17-09 street'}
    for s, per in R['sets'].items():
        groups = list(GROUPS[s]) + (['all'] if len(GROUPS[s]) > 1 else [])
        L.append(f'## {names[s]}\n')
        L.append('| Model | ' + ' | '.join(groups) + ' |')
        L.append('|---|' + '---|' * len(groups))
        for m in a.models:
            L.append(f'| {m} | ' + ' | '.join(
                f"{pct(per[m][g]['precision'])} / {pct(per[m][g]['recall'])} / {pct(per[m][g]['f1'])}" for g in groups) + ' |')
        L.append('\nCounts (found · missed · false · duplicate):\n')
        L.append('| Model | ' + ' | '.join(groups) + ' |')
        L.append('|---|' + '---|' * len(groups))
        for m in a.models:
            L.append(f'| {m} | ' + ' | '.join(
                f"{per[m][g]['found']} · {per[m][g]['missed']} · {per[m][g]['false']} · {per[m][g]['duplicate']}"
                for g in groups) + ' |')
        L.append('')
    (HERE / 'detected_results.md').write_text('\n'.join(L))
    print('wrote eval/detected_results.md')


if __name__ == '__main__':
    main()
