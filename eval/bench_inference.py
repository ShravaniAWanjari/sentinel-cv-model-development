"""Inference timing on this machine for every saved rule, on the clip it is set on (no cloud GPU).

Runs the same steps as server/runner.py, timing each one per frame:
  decode    read and sample the clip at the rule's test rate (detection/video.py frames())
  detect    YOLO11s + ByteTrack (detection/Detector, imgsz 960, MPS when available)
  rule      the use case's update(frame) (usecases/, standard-library Python)
  annotate  boxes and zones drawn on the frame and written to the alert clip
Report use cases (FE-OP-20) also time finish() and the report pictures (frame, occluder cut-out, thumbnail).
Every clip runs to the end (no stop at the first alert), so rates are comparable. The first 3 frames of each run
are warm-up and left out (the first frame, which loads the model, is reported on its own).
Per clip it also splits detection into the model's forward pass (GPU synchronised) and non-max suppression on the
GPU vs the CPU, since ultralytics' reported 'inference' time on MPS is asynchronous and hides the real cost.

  PYTHONPATH=. .venv/bin/python eval/bench_inference.py [--fps 3 5] [--cpu-check]
Writes eval/bench_results.md and eval/bench_results.json.
"""
from __future__ import annotations
import argparse, json, platform, statistics, subprocess, tempfile, time
from pathlib import Path

import torch, ultralytics

import usecases
from detection import Detector
from detection.video import frames, info
from server.annotate import draw_frame, ClipWriter
from server.heatmap import draw_layers

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data'
WARMUP = 3


def load(name):
    store = json.loads((DATA / 'store.json').read_text())
    items = store.get(name, [])
    return list(items.values()) if isinstance(items, dict) else items


def stats(xs):
    if not xs:
        return {'mean': None, 'p50': None, 'p95': None}
    s = sorted(xs)
    return {'mean': statistics.fmean(s), 'p50': s[len(s) // 2], 'p95': s[min(len(s) - 1, int(0.95 * len(s)))]}


def bench(rule, clip, fps, device=None):
    params = (clip.get('ground') or {}).get('params')
    uc = usecases.create(rule['usecase'], rule.get('settings'), rule.get('zones'), params)
    det = Detector(device=device)
    first_ms = None
    zones, min_conf = rule.get('zones', []), uc.settings.get('min_conf', 0.0)
    numbered = bool(uc.META['zones'].get('corners'))
    times = {'decode': [], 'detect': [], 'rule': [], 'annotate': []}
    objects, alerts, frame, middle = [], 0, None, None
    seconds = info(clip['path'])['seconds'] or 1.0
    with tempfile.TemporaryDirectory() as tmp:
        writer = ClipWriter(Path(tmp) / 'bench.mp4', fps)
        it, k = frames(clip['path'], fps), 0
        wall0 = time.perf_counter()
        while True:
            a = time.perf_counter()
            try:
                t, image = next(it)
            except StopIteration:
                break
            b = time.perf_counter()
            frame = det.detect(image, t)
            c = time.perf_counter()
            if first_ms is None:
                first_ms = (c - b) * 1000
            out = uc.update(frame)
            d = time.perf_counter()
            shown = draw_frame(image, frame, zones, min_conf, rule['usecase'], out[0] if out else None, numbered,
                               uc.labels())
            writer.write(shown)
            e = time.perf_counter()
            if middle is None or abs(t - seconds / 2) < abs(middle[0] - seconds / 2):
                middle = (t, image.copy())
            alerts += len(out)
            k += 1
            if k > WARMUP:
                for key, v in zip(times, (b - a, c - b, d - c, e - d)):
                    times[key].append(v * 1000)
                objects.append(len(frame['objects']))
        wall = time.perf_counter() - wall0
        writer.close()
    report = None
    if uc.META.get('output') == 'report' and frame is not None:
        a = time.perf_counter()
        reps = uc.finish(frame)
        b = time.perf_counter()
        draw_layers(middle[1], reps[0]) if reps else None             # frame, occluder cut-out, thumbnail
        c = time.perf_counter()
        report = {'finish_ms': (b - a) * 1000, 'pictures_ms': (c - b) * 1000}
    per = {k: stats(v) for k, v in times.items()}
    total = statistics.fmean([sum(x) for x in zip(*times.values())]) if times['detect'] else None
    return {'rule_id': rule['id'], 'usecase': rule['usecase'], 'rule': rule['name'], 'clip': clip['name'],
            'size': f"{clip.get('width')}x{clip.get('height')}", 'fps': fps, 'device': det.device,
            'frames': k, 'timed_frames': len(times['detect']), 'clip_s': round(seconds, 1),
            'first_frame_ms': round(first_ms or 0, 1), 'wall_s': round(wall, 2), 'alerts_seen': alerts,
            'objects_per_frame': round(statistics.fmean(objects), 1) if objects else 0,
            'ms': per, 'total_ms': total, 'max_fps': 1000 / total if total else None,
            'realtime_x': (1000 / total) / fps if total else None, 'report': report}


def breakdown(clip, fps=5, n=25):
    """Where detection time goes on one clip: model forward (synchronised), NMS on the GPU, NMS on the CPU."""
    from ultralytics.utils.nms import non_max_suppression
    from detection.detector import CLASSES
    det = Detector()
    imgs = []
    for _, im in frames(clip['path'], fps):
        imgs.append(im)
        if len(imgs) >= n:
            break
    det.model.predict(imgs[0], imgsz=det.imgsz, device=det.device, verbose=False)
    p, sync = det.model.predictor, (torch.mps.synchronize if det.device == 'mps' else (lambda: None))
    fw, gpu, cpu = [], [], []
    for im in imgs:
        x = p.preprocess([im])
        sync(); a = time.perf_counter()
        out = p.model(x)
        out = out[0] if isinstance(out, (list, tuple)) else out
        sync(); b = time.perf_counter()
        non_max_suppression(out, det.conf, 0.7, classes=list(CLASSES)); sync(); c = time.perf_counter()
        non_max_suppression(out.cpu(), det.conf, 0.7, classes=list(CLASSES)); d = time.perf_counter()
        fw.append((b - a) * 1000); gpu.append((c - b) * 1000); cpu.append((d - c) * 1000)
    m = lambda v: round(statistics.fmean(v[WARMUP:]), 1)
    return {'clip': clip['name'], 'device': det.device, 'forward_ms': m(fw), 'nms_gpu_ms': m(gpu), 'nms_cpu_ms': m(cpu)}


def fmt(v, nd=1):
    return '—' if v is None else f'{v:.{nd}f}'


def write_md(rows, cpu, meta, skipped=(), parts=()):
    L = [f"# Inference timing on this Mac", '',
         f"{meta['chip']}, {meta['memory_gb']} GB, macOS {meta['macos']} · torch {meta['torch']} · ultralytics "
         f"{meta['ultralytics']} · YOLO11s + ByteTrack, imgsz 960 · run {meta['when']}", '',
         'Per analysed frame, mean ms (p95 in brackets). *Total* is the whole pipeline per frame; *max fps* is how '
         'many frames a second one stream could take; *× real time* is max fps over the test rate (above 1 keeps up).',
         '', '| Rule | Use case | Clip | fps | Device | Frames | Objects/frame | Decode | Detect + track | Rule | Annotate | Total | Max fps | × real time |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in rows + cpu:
        m = r['ms']
        cell = lambda k: f"{fmt(m[k]['mean'])} ({fmt(m[k]['p95'])})"
        rule_ms = f"{fmt(m['rule']['mean'], 3)} ({fmt(m['rule']['p95'], 3)})"
        L.append(f"| {r['rule']} | {r['usecase']} | {r['clip']} | {r['fps']:g} | {r['device']} | {r['timed_frames']} | "
                 f"{r['objects_per_frame']} | {cell('decode')} | {cell('detect')} | {rule_ms} | {cell('annotate')} | "
                 f"{fmt(r['total_ms'])} | {fmt(r['max_fps'])} | {fmt(r['realtime_x'])} |")
    reps = [r for r in rows if r['report']]
    if reps:
        L += ['', '**End-of-clip report (FE-OP-20)**, once per clip:', '']
        for r in reps:
            L.append(f"- {r['clip']} at {r['fps']:g} fps: finish() {fmt(r['report']['finish_ms'])} ms, report pictures "
                     f"(frame, occluder cut-out with yolo11s-seg, thumbnail) {fmt(r['report']['pictures_ms'])} ms")
    if parts:
        L += ['', '**Where the detection time goes** (per frame, 5 fps sample, GPU synchronised):', '',
              '| Clip | Model forward | NMS on GPU | NMS on CPU (incl. copy) |', '|---|---|---|---|']
        L += [f"| {p['clip']} | {p['forward_ms']} ms | {p['nms_gpu_ms']} ms | {p['nms_cpu_ms']} ms |" for p in parts]
    gpu = [r for r in rows if r['device'] != 'cpu']
    det = [r['ms']['detect']['mean'] for r in gpu]
    rule = [r['ms']['rule']['mean'] for r in rows]
    quiet = [r['total_ms'] for r in gpu if r['objects_per_frame'] < 8]
    busy = [r['total_ms'] for r in gpu if r['objects_per_frame'] >= 8]
    streams = lambda ms, fps: int(1000 / ms / fps)
    L += ['', '**Summary**', '',
          f"- Detect + track on {gpu[0]['device'].upper()}: {fmt(min(det))}–{fmt(max(det))} ms a frame; it grows with the "
          'number of objects because non-max suppression runs on the GPU (see above).',
          f"- Rule logic: {fmt(min(rule), 3)}–{fmt(max(rule), 3)} ms a frame, under "
          f"{fmt(100 * max(r['ms']['rule']['mean'] / r['total_ms'] for r in rows), 1)}% of the pipeline.",
          f"- First frame of a run (loads the model): {fmt(statistics.fmean(r['first_frame_ms'] for r in gpu))} ms on average."]
    if quiet and busy:
        q, b = statistics.fmean(quiet), statistics.fmean(busy)
        L.append(f"- Streams one Mac could run at once, whole pipeline, no batching: quiet scenes ({fmt(q)} ms a frame) about "
                 f"{streams(q, 5)} at 5 fps / {streams(q, 3)} at 3 fps; busy scenes ({fmt(b)} ms) about "
                 f"{streams(b, 5)} at 5 fps / {streams(b, 3)} at 3 fps.")
    if skipped:
        L += ['', '**Not timed** (the rule cannot start on its clip):', '']
        L += [f"- {r['name']} ({r['usecase']}) on {c['name']}: {e}" for r, c, e in skipped]
    (HERE / 'bench_results.md').write_text('\n'.join(L) + '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fps', nargs='+', type=float, default=[3, 5])
    ap.add_argument('--cpu-check', action='store_true', help='also time one clip on the CPU, for comparison')
    args = ap.parse_args()
    rules, clips = load('rules'), {c['id']: c for c in load('clips')}
    rows, skipped = [], []
    for rule in rules:
        clip = clips.get(rule.get('clip_id'))
        if not clip:
            print('skip (no clip):', rule['name'])
            continue
        try:
            usecases.create(rule['usecase'], rule.get('settings'), rule.get('zones'), (clip.get('ground') or {}).get('params'))
        except ValueError as e:                                  # the runner would refuse it too
            skipped.append((rule, clip, str(e)))
            print('skip:', rule['name'], '-', e)
            continue
        for fps in args.fps:
            r = bench(rule, clip, fps)
            rows.append(r)
            print(f"{r['usecase']:9} {r['clip'][:22]:22} {fps:g}fps {r['device']}  detect {r['ms']['detect']['mean']:.1f} ms  "
                  f"rule {r['ms']['rule']['mean']:.3f} ms  total {r['total_ms']:.1f} ms  max {r['max_fps']:.1f} fps")
    cpu = []
    if args.cpu_check and rules:
        rule = next((r for r in rules if r['usecase'] == 'FE-OP-20'), rules[0])
        r = bench(rule, clips[rule['clip_id']], max(args.fps), device='cpu')
        cpu.append(r)
        print(f"CPU check {r['clip']}: detect {r['ms']['detect']['mean']:.1f} ms")
    meta = {'chip': subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True, text=True).stdout.strip(),
            'memory_gb': round(int(subprocess.run(['sysctl', '-n', 'hw.memsize'], capture_output=True, text=True).stdout) / 2**30),
            'macos': platform.mac_ver()[0], 'torch': torch.__version__, 'ultralytics': ultralytics.__version__,
            'when': time.strftime('%Y-%m-%d %H:%M')}
    parts, seen = [], []
    for r in rules:
        c = clips.get(r.get('clip_id'))
        if c and c['id'] not in seen and not any(sk[0]['id'] == r['id'] for sk in skipped):
            seen.append(c['id'])
            parts.append(breakdown(c))
            print('breakdown', parts[-1])
    (HERE / 'bench_results.json').write_text(json.dumps({'meta': meta, 'runs': rows + cpu, 'detect_breakdown': parts}, indent=1))
    write_md(rows, cpu, meta, skipped, parts)


if __name__ == '__main__':
    main()
