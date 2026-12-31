"""Run every case in cases.json at 3 and 5 fps and check the FIRST alert (the server now runs the whole clip and
saves every alert; the first one is still what each case's expectation describes).

    .venv/bin/python -m eval.run_cases [--fps 3 5] [--only FE-OP-10 FE-OP-11]
Writes eval/results.md and eval/results.json.
"""
import argparse, json, time
from pathlib import Path
from detection import Detector, frames, info
import usecases
from usecases import ground as groundmod
from eval.paths import resolve

HERE = Path(__file__).resolve().parent
ZONES = {'lower60': [{'name': 'Lower 60%', 'polygon': [[0, 0.4], [1, 0.4], [1, 1], [0, 1]]}]}


def clip_path(clip, clips_dir):
    """A clip is a file name in clips_dir, or a path relative to the project (archive/...)."""
    p = resolve(clip)
    return p if p.exists() else clips_dir / clip


def ground_for(clip, clips_dir, grounds):
    """The clip's ground setup (as entered on the Ground page), fitted; None when the clip has none."""
    if clip not in grounds:
        return None
    i = info(clip_path(clip, clips_dir))
    return groundmod.solve(grounds[clip], i['width'], i['height'])


def run_case(case, clips_dir, fps, grounds):
    zones = case.get('zones') or []
    zones = ZONES[zones] if isinstance(zones, str) else zones
    uc = usecases.create(case['usecase'], case.get('settings'), zones, ground_for(case['clip'], clips_dir, grounds))
    det, n, t0, f = Detector(addons=uc.META.get('models', [])), 0, time.time(), None
    for t, image in frames(clip_path(case['clip'], clips_dir), fps):
        n += 1
        f = det.detect(image, t)
        alerts = uc.update(f)
        if alerts:
            return {'alert_t': round(t, 2), 'message': alerts[0]['message'], 'frames': n, 'secs': round(time.time() - t0, 1)}
    reports = uc.finish(f) if f else []          # report use cases (heat map) report at the end of the clip
    if reports:
        return {'alert_t': None, 'report': reports[0]['data'], 'message': reports[0]['message'], 'frames': n,
                'secs': round(time.time() - t0, 1)}
    return {'alert_t': None, 'message': '', 'frames': n, 'secs': round(time.time() - t0, 1)}


def report_verdict(expect, rep):
    """expect: {'people': [lo, hi], 'busiest_in': [x0, y0, x1, y1] in fractions, or null when nobody}."""
    if rep is None:
        return 'NO REPORT'
    lo, hi = expect['people']
    if not lo <= rep['people'] <= hi:
        return 'WRONG COUNT'
    box, b = expect.get('busiest_in'), rep.get('busiest')
    if box is None:
        return 'pass' if b is None else 'WRONG SPOT'
    if b is None:
        return 'WRONG SPOT'
    x, y = b['point']
    return 'pass' if box[0] <= x <= box[2] and box[1] <= y <= box[3] else 'WRONG SPOT'


def verdict(expect, alert_t):
    if expect is None:
        return 'pass' if alert_t is None else 'FALSE ALERT'
    if alert_t is None:
        return 'MISSED'
    return 'pass' if expect[0] <= alert_t <= expect[1] else 'WRONG TIME'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fps', type=float, nargs='+', default=[3, 5])
    ap.add_argument('--only', nargs='*', help='use case ids to run (default: all)')
    a = ap.parse_args()
    spec = json.loads((HERE / 'cases.json').read_text())
    clips_dir = Path(spec['clips_dir']).expanduser()
    rows = []
    for case in spec['cases']:
        if a.only and case['usecase'] not in a.only:
            continue
        for fps in a.fps:
            r = run_case(case, clips_dir, fps, spec.get('grounds', {}))
            exp = case.get('expect_report', case.get('expect'))
            r.update(name=case['name'], usecase=case['usecase'], clip=case['clip'], fps=fps, expect=exp,
                     verdict=report_verdict(exp, r.get('report')) if 'expect_report' in case else verdict(exp, r['alert_t']))
            if r.get('report'):                      # keep the results file small: just what was checked
                rep = r.pop('report')
                r['got'] = f"{rep['people']} people, busiest {rep['busiest']['point'] if rep['busiest'] else 'none'}"
            rows.append(r)
            print(f"{r['usecase']} {fps:g}fps {r['verdict']:<11} {case['name']} -> {r['alert_t']} {r['message']}", flush=True)
    (HERE / 'results.json').write_text(json.dumps(rows, indent=1))
    lines = ['# Use-case test results', '', f"{time.strftime('%d %b %Y %H:%M')} · YOLO11s (COCO) + ByteTrack · stops at the first alert", '',
             '| Use case | Case | Clip | fps | Expected first alert | Got | Result | Message |', '|---|---|---|---|---|---|---|---|']
    for r in rows:
        if isinstance(r['expect'], dict):
            exp = f"{r['expect']['people'][0]}–{r['expect']['people'][1]} people, busiest in {r['expect'].get('busiest_in')}"
        else:
            exp = 'none' if r['expect'] is None else f"{r['expect'][0]}–{r['expect'][1]} s"
        got = r.get('got') or ('—' if r['alert_t'] is None else f"{r['alert_t']} s")
        lines.append(f"| {r['usecase']} | {r['name']} | {r['clip']} | {r['fps']:g} | {exp} | {got} | {r['verdict']} | {r['message']} |")
    for uc in sorted({r['usecase'] for r in rows}):
        for fps in a.fps:
            sub = [r for r in rows if r['usecase'] == uc and r['fps'] == fps]
            lines.append(f"\n**{uc} at {fps:g} fps: {sum(r['verdict'] == 'pass' for r in sub)}/{len(sub)} pass**")
    (HERE / 'results.md').write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
