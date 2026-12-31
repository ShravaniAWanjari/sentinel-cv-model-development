# Sentinel – use-case development (pretrained models)

Building the Sentinel detection use cases one at a time with pretrained models, with a small page to test each
one on clips. Separate from the port-safety demos.

Current set (28 Dec 2026). Rules that overlap share one engine: the zone family (`usecases/zone_rule.py`), lines
(`fe_sc_01_line_crossing.py` + `motion.py`) and the person checks (`usecases/person_check.py`).

| Use case | Built on | Model | Status |
|---|---|---|---|
| FE-OP-09 Person near a vehicle | own | COCO | built, tested on clips |
| FE-OP-01 Restricted zone | zone family | COCO | built, tested on clips |
| FE-PS-01 Helmet and vest | person check | PPE add-on (SafeSight YOLOv8s) + hi-vis colour check | built; whole-clip check at 3 and 5 fps on 6 clips: every alert correct (3 bare heads at dusk, helmetless worker and suited visitor on the generated port clip), no alerts on the 4 compliant clips |
| FE-PS-18 Walkway not used | zone family (outside every walkway, walkers only) | COCO | built, tested on clips (Container yard walkers) |
| FE-OP-03 Lift zone | zone family (always, or only while equipment is in it) | COCO | built, tested on clips (worker beside a hanging pallet); the load itself needs a load model |
| FE-SC-01 Line crossing | lines | COCO | built, tested on clips (Dusk-Five-workers, both directions) |
| FE-PV-01 Fire and smoke | own (fire and smoke are separate alerts) | fire add-on (D-Fire YOLOv8n) | built, tested on clips (Fire alert; night quay without fire) |
| FE-OP-11 Wrong direction | own | COCO + ground setup | built, tested on clips |
| FE-OP-10 Speeding | own | COCO + ground setup | built, tested on clips |
| FE-PS-10 Phone use | person check | COCO cell phone | built, tested on clips (Phone in the rain; Dock area without phones) |
| FE-OP-27 Dangerous goods zone | zone family (people + unrelated vehicles) | COCO | built, tested on clips (Container yard walkers) |
| FE-OP-46 Failure to stop | lines + standing-still history | COCO (ground optional) | built, tested on clips (Parking lot exit) |
| FE-OP-14 Stopped vehicle | own | COCO (ground optional) | built, tested on clips |

Clip checks: `eval/cases.json` has 50 cases over the 13 use cases (alert and no-alert); all pass at 3 and 5 fps
(`eval/results.md`, 28 Dec 2026). Known limit: at 3 fps the tracker can miss a fast car far from the camera until it
is close (Parking lot: 34 km/h at 5 fps, not picked up at 3 fps).

Set aside on 28 Dec 2026 (not registered, kept with their tests and eval cases in `archive/test-site-2026-12-28/`):
FE-OP-12 vehicle zones, FE-OP-15 vehicle dwell, FE-OP-20 workforce paths (its report view, `web/js/report-view.js`,
`flow-view.js` and `server/heatmap.py`, is still in place). The earlier test site (clips, rules, runs, alerts,
annotated videos) is in the same folder; `rules-set-aside.json` has its rules and clips.

## Layout

```
detection/   video in -> tracked objects out (JSON). Copy this folder as is to run detection elsewhere.
usecases/    one file per use case: rules only, standard-library Python, frame JSON in -> alerts out.
server/      thin FastAPI app: clips, rules, runs, alerts. Joins detection and use cases, nothing else.
web/         the test page: plain HTML + one JS module per screen (maps to Angular components later).
             server/annotate.py draws the inspection clips (viewer only; detection and rules don't use it).
eval/        test cases with ground truth, and a runner (3 and 5 fps).
tests/       rule unit tests (no detector needed).
data/        clips list, rules, alerts, snapshots (local, not for sharing).
```

Detection and rules only meet through the frame JSON documented in `detection/README.md`:

```
video ──> detection/ ──frame JSON──> usecases/<one file per use case> ──> alert JSON ──> server/ ──> web/
```

So the Angular team can (a) keep `detection/` as a Python service, (b) port each `usecases/*.py` file to
TypeScript or keep it server-side, and (c) rebuild the three screens from `web/js/*.js` against the same API.

## Run

```bash
cd ~/Sentinel
.venv/bin/python -m uvicorn server.app:app --port 8850     # then open http://localhost:8850
.venv/bin/python -m pytest                                 # rule tests
.venv/bin/python -m eval.run_cases --fps 3 5               # clip cases -> eval/results.md
PYTHONPATH=. .venv/bin/python eval/bench_inference.py --cpu-check   # timing per rule on this Mac -> eval/bench_results.md
```

### With Docker (one command)

```bash
docker compose up --build        # from this folder; then open http://localhost:8850
```

- **Kept between runs:** `data/` (clips, rules, alerts) is shared with the container. Weights it downloads (RF-DETR) go in the `sentinel-cache` volume, so they download once.
- **Model weights:** put the `.pt` files in `detection/models/` (they are not in git). The fire and PPE rules need theirs.
- **Clips added by path:** files in `~/Downloads` or `archive/` keep working, because those folders appear in the container at the same paths, read-only. Run the command from this folder so the paths line up.
- **Speed:** detection runs on the CPU inside Docker, so it is slower than the Mac's native GPU path.
- **Estimate from depth:** answers "not installed" in the container, because Depth Anything 3 needs its own environment. Use the native run for it.
- **Another port:** `SENTINEL_PORT=8851 docker compose up`. Don't run the native server and the container on the same `data/` at the same time.

## The test page

1. **Clips**: add a video (upload, or a path on this Mac). The original file is never changed or deleted.
   **Run** beside a clip runs every rule set on it, each over the whole clip. A clip with no rule gets a
   detection-only run over the whole clip; **View clip** plays its box-annotated video. Detection never runs on its
   own: it only starts from a Run button (the page polls status every 1.5 s only while a run is going).
2. **Rules**: pick a use case and a clip, click points on the picture to draw zones, adjust the settings
   (the form comes from the use case's `META`), choose 3, 5 or 8 frames a second, then **Save and run**.
   A run goes to the end of the clip and every alert it raises goes to the Alerts table (from 28 Dec 2026;
   before that a run stopped at its first alert).
   Report use cases (FE-OP-20, set aside for now) never alert: they run the whole clip and add one report to the Alerts table at
   the end ("whole clip"). It opens as a Workforce activity view: activity zones over the clip, updating as it
   plays, with occupancy and a People present chart; movement corridors (bands as wide as walkers spread, small
   direction chevrons, hatched vehicle-overlap areas; a top-down flow map when the camera has a ground setup;
   drawn by `web/js/flow-view.js`); and the box-annotated clip. `server/heatmap.py` saves the frame and, if
   `detection/models/yolo11s-seg.pt` is present, a cut-out of the people and vehicles so corridors pass behind them.
3. **Alerts**: newest first, new ones highlighted until opened. Click an alert to play its **box-annotated clip**:
   every analysed frame with all detected boxes (class, track id, confidence), the zones, boxes the rule ignored
   for low confidence (grey, dashed) and the alerted objects in red. Frame-by-frame steps (◀ ▶ or arrow keys),
   0.25×/0.5×/1× speed, and "Go to alert". The clip is the whole run (video time = clip time); each alert's
   objects stay red with its message in the banner for 1.5 s, and the run's other alerts are buttons under the clip.

Each run also keeps the raw detections (`data/frames/<run>.jsonl`, one frame JSON per line) for closer analysis.

### Ground setup (one per camera): metres from a picture

Rules that measure in metres (FE-OP-10 speeding and FE-OP-11 wrong direction need it; FE-OP-09 proximity uses it
when there is one) share one **ground setup per camera**: Clips, **Ground** button. Nobody has to know the camera's
height, tilt or lens. The admin marks things in the picture whose real size they know, and the page fits a camera
model to them (`usecases/ground.py`, the same maths in `web/js/ground-model.js`):

| Tool | What the admin does | Good for |
|---|---|---|
| Length on the ground | clicks both ends, picks what it is (parking bay 2.5 × 5 m, lane 3.5 m, 20/40 ft container 6.06/12.19 m, car 4.5 m, …) or types metres | scale; lengths going *away* from the camera matter most for speeds |
| Height of something | clicks its foot, then its top (person 1.7 m, door 2.1 m, container 2.59 m, truck with container 4.0 m, …) | scale near and far |
| Find people in this clip | one button: clear, upright people in the clip become 1.7 m heights | cameras that see people; no clicking |
| Horizon | clicks two points where the sea or a flat yard meets the sky | how much the camera looks down |
| Camera height | types the mast height, if known | pins the scale |

Checking it, by eye, before saving:
- **Grid**: squares of 1, 2, 5 or 10 m drawn on the ground in perspective, with distance marks and the horizon. They
  should line up with bay and lane lines and look square on the ground.
- **Ghost person**: a 1.7 m figure follows the mouse. Real people at that spot should be the same size.
- **Readout**: "23.4 m from the camera · 1 pixel ≈ 4 cm here".
- **Ruler**: click two points to measure anything you can check.
- **Each measurement** shows what the model makes of it (green within 10%, orange within 20%, red beyond), and the
  result gives **Good / Fair / Poor** with the typical error (each length predicted from the others) and plain
  advice: "add a length that runs away from the camera", "'Bay width' does not fit the others: check its clicks".

The fit is a flat-ground pinhole camera (height, tilt, roll, field of view) found by least squares with gentle
priors (normal lens, level, ~6 m mast), so two or three measurements already give a usable result. Limits: the
ground must be roughly flat, and fish-eye or very wide lenses will be off near the picture edges.

FE-OP-11's lane is still drawn as 4 corners (1–2 one end, 3–4 the other) to give the direction; the metres come
from the ground setup. The eval clips carry their ground setups in `eval/cases.json` (`grounds`).

## API (for the Angular app)

| Method | Path | |
|---|---|---|
| GET | `/api/usecases` | use cases with their settings form and zone needs |
| GET, POST | `/api/clips` | list; upload (multipart `file`, `name`) |
| POST | `/api/clips/from-path` | `{path, name}` add a file already on the machine |
| DELETE | `/api/clips/{id}` | remove from the list (only deletes files that were uploaded) |
| GET | `/api/clips/{id}/frame?t=2.5` | JPEG of the frame at t seconds |
| GET, POST | `/api/rules` | `{name, usecase, clip_id, zones: [{name, polygon}], settings, fps}` |
| PUT, DELETE | `/api/rules/{id}` | |
| POST | `/api/rules/{id}/run` | start a run (queued, one at a time; whole clip, every alert saved) |
| GET | `/api/ground/presets` | known sizes offered on the Ground page |
| POST | `/api/clips/{id}/ground/solve` | `{measurements, camera_height_m, lens}` → fitted camera + report (no save) |
| PUT, DELETE | `/api/clips/{id}/ground` | save (fit + report stored on the clip as `ground`), remove |
| POST | `/api/clips/{id}/ground/people` | upright people in the clip as 1.7 m height measurements |
| POST | `/api/clips/{id}/run?fps=5` | run every rule on the clip, or detection only if it has none |
| GET | `/api/runs` | status: queued, running, alerted, no alert, failed; progress 0–1; `alerts` (count), `alert_ids` |
| GET, DELETE | `/api/alerts` | list (newest first); clear |
| POST | `/api/alerts/{id}/seen` | mark seen |
| GET | `/api/snapshots/{file}` | alert picture with zone and boxes |
| GET | `/api/videos/{file}` | box-annotated clip of a run (H.264 MP4, one frame per analysed frame) |

## Adding a use case

1. Write `usecases/fe_xx_nn_name.py` with a `UseCase` subclass (see `usecases/README.md`).
2. Register it in `usecases/__init__.py`.
3. Add rule tests in `tests/` and clip cases in `eval/cases.json`.
4. If it needs a model besides COCO, list it in `META['models']` (e.g. `['fire']`); the runner then starts the
   detector with that add-on (`detection/addons.py` `ADDONS`).

The page picks it up with no changes.

## Licences

The main detector is RF-DETR Small with ByteTrack from Roboflow `trackers`, both Apache 2.0 (since 30 Dec 2026;
before that YOLO11s, then briefly YOLO26s). The YOLO path (`YoloDetector`) and the Ultralytics library are AGPL-3.0:
fine for comparison on this test bench, not for a closed product without an Ultralytics Enterprise licence. The fire add-on (`dfire-yolov8n.pt`) is a YOLOv8n trained
on the D-Fire dataset, copied from the port-safety fire work; same AGPL-3.0 note, and the add-ons still run through Ultralytics until they are retrained on an Apache model. The PPE add-on (`ppe.pt`) is
[killuminati1/construction-ppe-yolov8](https://huggingface.co/killuminati1/construction-ppe-yolov8) (YOLOv8s,
downloaded 28 Dec 2026, sha256 31ef3ca0…3533): weights labelled Apache 2.0, but trained on unnamed Roboflow
datasets, so it is for testing only. For the product, train on the Ultralytics Construction-PPE dataset (CC BY 4.0). Everything in `usecases/`,
`server/` and `web/` is ours.
