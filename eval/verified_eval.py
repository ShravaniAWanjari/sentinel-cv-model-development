"""Scores after a person has checked the review pool (eval/verify_pool.py): what each model gets right against what is
really in the pictures, not only against the labels.

Verdicts per pool item live in eval/review/pool/{set}_claude.json ({item n: verdict}); the user's own checks from
the review site (eval/review/pool/{set}_you.json) take priority wherever they exist.
  box    ok / dup / fp      label  miss / bad      faint  ok / dup / fp      (? or absent = not decided)

Per model and group:
  correct boxes  = boxes on a label + boxes on a real unlabelled object (the first box per object; later ones are
                   duplicates)
  false boxes    = everything else the model boxed (undecided boxes stay false, as in the automatic score)
  real objects   = labels that are not bad + real unlabelled objects any model boxed + real objects only a faint box
                   pointed at (missed by every model)
  recall         = real objects the model boxed / real objects

Recall is also given for objects at least MIN_H px tall only (the size a safety camera needs to see), because most
of what nobody caught on COCO is a speck in the distance.

Where only a sample was checked (all of COCO; the faint boxes under 0.2 elsewhere), the checked share is scaled up to
the whole and a 95% range comes from re-drawing the sample 1000 times.

Writes eval/verified_results.md / .json, and copies the verdicts into per-model marks for the review site
(eval/review/verdicts/claude/), never replacing a mark that is already there.
Run:  PYTHONPATH=. .venv/bin/python -m eval.verified_eval
"""
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from eval.detected_eval import GROUPS

HERE = Path(__file__).resolve().parent
R = HERE / 'review'
MODELS = ['yolo11s', 'yolo26s', 'yolo26m', 'rfdetr-small', 'rfdetr-small@640', 'rfdetr-small@768']
NAMES = {'yolo11s': 'YOLO11s', 'yolo26s': 'YOLO26s', 'yolo26m': 'YOLO26m', 'rfdetr-small': 'RF-DETR Small 512',
         'rfdetr-small@640': 'RF-DETR Small 640', 'rfdetr-small@768': 'RF-DETR Small 768'}
SETS = {'forklift': 'Forklift set', 'mot': 'MOT17-09 street', 'coco': 'COCO val2017'}
B = 1000
MIN_H = 32


def strata(set_name, items, verdict):
    """Items grouped into strata; each stratum is (all items, checked items). A stratum is fully checked when the two
    are the same list."""
    st = defaultdict(lambda: ([], []))
    for x in items:
        if x['kind'] == 'faint':
            key = ('faint', 'hi' if x['score'] >= 0.2 else 'lo') if set_name != 'coco' else ('faint', 'all')
        else:
            key = (x['kind'], 'all')
        st[key][0].append(x)
        sampled = x.get('sampled') if set_name == 'coco' else (key != ('faint', 'lo') or x.get('looked'))
        if sampled:
            st[key][1].append(x)
    return st


def counts(set_name, model, data, items_by_kind, verdict, weights):
    """found, false, real for each group. weights: item n -> how many items of the whole it stands for (1 when the
    whole stratum was checked, N/n for a sample, 0 if not drawn)."""
    groups = list(GROUPS[set_name])
    tp = defaultdict(float); fp = defaultdict(float); fn = defaultdict(float)
    tpb = defaultdict(float); fnb = defaultdict(float)      # recall counts for objects >= MIN_H px tall
    big = lambda b: b[3] - b[1] >= MIN_H
    member = {}                                   # (img, det k) -> box item, for this model
    for x in items_by_kind['box']:
        for m, k in x['members']:
            if m == model:
                member[(x['img'], k)] = x
    label_item = {(x['img'], x['gt']): x for x in items_by_kind['label']}
    for im in data['images']:
        seen = set()
        for k, d in enumerate(im['dets']):
            g = d['group']
            if d['status'] == 'hit':
                tp[g] += 1
                if big(im['gt'][d['match']]['box']):
                    tpb[g] += 1
            elif d['status'] in ('false', 'duplicate'):
                x = member.get((im['id'], k))
                w = weights.get(x['n'], 0) if x else 0
                if x is None or w == 0:
                    continue                      # handled below by the box-item share (sampled sets) or never drawn
                if verdict.get(x['n']) == 'ok' and x['n'] not in seen:
                    seen.add(x['n']); tp[g] += w
                    if big(x['box']):
                        tpb[g] += w
                else:
                    fp[g] += w
        for k, gt in enumerate(im['gt']):
            if gt['status'] == 'missed':
                x = label_item.get((im['id'], k))
                w = weights.get(x['n'], 0) if x else 0
                if w and verdict.get(x['n']) != 'bad':
                    fn[gt['group']] += w
                    if big(gt['box']):
                        fnb[gt['group']] += w
    # real unlabelled objects this model did not box: box items marked ok that it has no member in, and faint finds
    for x in items_by_kind['box']:
        w = weights.get(x['n'], 0)
        if w and verdict.get(x['n']) == 'ok' and not any(m == model for m, _ in x['members']):
            fn[x['group']] += w
            if big(x['box']):
                fnb[x['group']] += w
    for x in items_by_kind['faint']:
        w = weights.get(x['n'], 0)
        if w and verdict.get(x['n']) == 'ok':
            fn[x['group']] += w
            if big(x['box']):
                fnb[x['group']] += w
    return groups, tp, fp, fn, tpb, fnb


def prf(t, f, n):
    p = t / (t + f) if t + f else float('nan')
    r = t / (t + n) if t + n else float('nan')
    return p, r, (2 * p * r / (p + r) if p + r else float('nan'))


def main():
    out = {}
    lines = ['# Scores against what is really in the pictures\n',
             f'Written by `eval/verified_eval.py` on {time.strftime("%d %b %Y")}. Every box with no label under it, every '
             'label a model missed, and faint boxes that point at objects nobody caught were checked by eye (all of '
             'them on the forklift set and MOT17; a random sample on COCO, scaled up, with 95% ranges). Precision / '
             'recall / F1 in percent, confidence 0.4; "R≥32px" is recall counting only objects at least 32 px tall.\n']
    for s in SETS:
        pf = R / 'pool' / f'{s}.json'
        vf = R / 'pool' / f'{s}_claude.json'
        if not pf.exists() or not vf.exists():
            continue
        P = json.load(open(pf)); verdict = {int(k): v for k, v in json.load(open(vf)).items()}
        yf = R / 'pool' / f'{s}_you.json'
        yours = {int(k): v for k, v in json.load(open(yf)).items()} if yf.exists() else {}
        changed = sum(verdict.get(k) != v for k, v in yours.items())
        verdict.update(yours)
        items = P['items']
        for x in items:
            if s != 'coco' and x['kind'] == 'faint' and x['score'] < 0.2 and x['n'] in verdict:
                x['looked'] = True
        st = strata(s, items, verdict)
        by_kind = {k: [x for x in items if x['kind'] == k] for k in ('box', 'label', 'faint')}
        datas = {m: json.load(open(R / 'data' / f'{s}__{m}.json')) for m in MODELS}

        def weights_for(draw):
            w = {}
            for key, (allx, chk) in st.items():
                sample = draw(chk)
                if not sample:
                    continue
                f = len(allx) / len(sample)
                for x in sample:
                    w[x['n']] = w.get(x['n'], 0) + f
            return w

        full = weights_for(lambda chk: chk)
        rng = np.random.default_rng(20261230)
        boots = [weights_for(lambda chk: [chk[i] for i in rng.integers(0, len(chk), len(chk))]) for _ in range(B)]
        sampled = any(len(a) != len(c) for a, c in st.values())
        out[s] = {}
        groups = list(GROUPS[s]) + (['all'] if len(GROUPS[s]) > 1 else [])
        rows = []
        for m in MODELS:
            def score(w):
                gs, tp, fp, fn, tpb, fnb = counts(s, m, datas[m], by_kind, verdict, w)
                res = {g: prf(tp[g], fp[g], fn[g]) + (tpb[g] / (tpb[g] + fnb[g]) if tpb[g] + fnb[g] else float('nan'),)
                       for g in gs}
                T = sum(tpb.values()); N = sum(fnb.values())
                res['all'] = prf(sum(tp.values()), sum(fp.values()), sum(fn.values())) + (T / (T + N) if T + N else float('nan'),)
                return res, tp, fp, fn
            res, tp, fp, fn = score(full)
            auto = datas[m]['scores']
            ci = {}
            if sampled:
                bs = [score(w)[0] for w in boots]
                for g in groups:
                    a = np.array([[b[g][i] for i in range(4)] for b in bs])
                    ci[g] = np.nanpercentile(a, [2.5, 97.5], axis=0).T.tolist()
            out[s][m] = {g: {'precision': res[g][0], 'recall': res[g][1], 'f1': res[g][2], 'recall_32px': res[g][3],
                             'auto': [auto[g]['precision'], auto[g]['recall'], auto[g]['f1']],
                             'range': ci.get(g)} for g in groups}
            out[s][m]['counts'] = {'correct': dict(tp), 'false': dict(fp), 'missed': dict(fn)}
            rows.append(m)
        # how many items, and what they turned out to be
        tally = defaultdict(lambda: defaultdict(float))
        for key, (allx, chk) in st.items():
            f = len(allx) / len(chk) if chk else 0
            for x in chk:
                tally[key[0]][verdict.get(x['n'], '?')] += f
        out[s]['_items'] = {k: dict(v) for k, v in tally.items()}
        lines.append(f'## {SETS[s]}\n')
        if yours:
            lines.append(f'The user checked {len(yours)} of these items on the review site; their answers are used, and '
                         f'differ from Claude\'s on {changed}.\n')
        lines.append('What the checked items turned out to be' + (' (scaled up from the sample)' if sampled else '') + ':\n')
        words = {'box': 'Boxes with no label', 'label': 'Labels a model missed', 'faint': 'Faint boxes where nothing was caught'}
        for k in ('box', 'label', 'faint'):
            if k in tally:
                lines.append(f"- {words[k]}: " + ', '.join(f'{v:.0f} {w}' for w, v in sorted(tally[k].items(), key=lambda t: -t[1])))
        lines.append('')
        lines.append('| Model | ' + ' | '.join(groups) + ' |')
        lines.append('|---|' + '---|' * len(groups))
        for m in rows:
            cells = []
            for g in groups:
                v = out[s][m][g]
                c = f"{100 * v['precision']:.1f} / {100 * v['recall']:.1f} / **{100 * v['f1']:.1f}** · R≥32px {100 * v['recall_32px']:.1f}"
                if v['range']:
                    c += f" (F1 {100 * v['range'][2][0]:.0f}–{100 * v['range'][2][1]:.0f}, R≥32 {100 * v['range'][3][0]:.0f}–{100 * v['range'][3][1]:.0f})"
                cells.append(c)
            lines.append(f'| {NAMES[m]} | ' + ' | '.join(cells) + ' |')
        lines.append('\nAutomatic (labels only) for comparison, F1: ' + '; '.join(
            f"{NAMES[m]} {100 * out[s][m]['all' if 'all' in groups else groups[0]]['auto'][2]:.1f}" for m in rows) + '\n')
        # per-model marks for the review site
        for m in MODELS:
            vp = R / 'verdicts' / 'claude' / f'{s}__{m}.json'
            V = json.load(open(vp)) if vp.exists() else {}
            n0 = len(V)
            for x in by_kind['box']:
                v = verdict.get(x['n'])
                if v in ('ok', 'dup', 'fp'):
                    mine = [k for mm, k in x['members'] if mm == m]
                    for j, k in enumerate(mine):
                        V.setdefault(f"{x['img']}|d|{k}", v if j == 0 else 'dup')
            for x in by_kind['label']:
                v = verdict.get(x['n'])
                if v in ('miss', 'bad') and m in x['missed_by']:
                    V.setdefault(f"{x['img']}|g|{x['gt']}", v)
            if len(V) != n0:
                vp.parent.mkdir(parents=True, exist_ok=True)
                json.dump(V, open(vp, 'w'), indent=0)
    json.dump(out, open(HERE / 'verified_results.json', 'w'), indent=1, default=float)
    (HERE / 'verified_results.md').write_text('\n'.join(lines))
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
