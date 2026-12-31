# detection

Video in, tracked objects out. No rules, no use cases, no server code: copy this folder as is to run detection
anywhere (a Python service behind the Angular app, an edge box, a notebook).

## Contract

One JSON object per analysed frame:

```json
{"t": 3.2, "width": 1280, "height": 720,
 "objects": [{"id": 4, "cls": "person", "box": [412.0, 220.5, 468.3, 391.0], "conf": 0.81}]}
```

- `t`: seconds into the clip. `width`, `height`: frame size in pixels.
- `box`: `[x1, y1, x2, y2]` in pixels. `id`: tracker id, stable for one object within one clip or stream.
- `cls`: one of `person, bicycle, car, motorcycle, bus, truck, boat` (COCO).

The use cases in `../usecases/` take exactly this and nothing else.

## Use

```bash
pip install -r requirements.txt
python -m detection.run_detection clip.mp4 --fps 5 > frames.jsonl
```

```python
from detection import Detector, frames
det = Detector()                      # one per clip / stream (the tracker keeps ids)
for t, image in frames('clip.mp4', fps=5):
    frame = det.detect(image, t)
```

## Model

- **Default (30 Dec 2026): RF-DETR Small + ByteTrack from Roboflow `trackers`** (`rfdetr_detector.py`, the class
  `detection.Detector`). Both Apache 2.0 (rfdetr 1.14.2, trackers 2.7.2), no Ultralytics code, so a closed product
  can ship them. COCO-pretrained weights download on first use to `~/.roboflow/models/rf-detr-small.pth`.
  Tracker settings mirror the old `tracker.yaml` (match from 0.3, new track from 0.4 over 2 frames, lost track kept
  3 s, IoU 0.2), with lost time counted in seconds. Objects appear from the second frame of a clip.
- `YoloDetector` (`detector.py`) keeps the Ultralytics path for comparison, with `tracker.yaml`.
- Add-ons (`addons.py`) are still Ultralytics YOLOv8 weights (AGPL) and load Ultralytics only when a rule needs them.
- `models/yolo26s.pt` (YoloDetector default): Ultralytics YOLO26s, COCO-pretrained, from the official
  release `ultralytics/assets` v8.4.0 (20,422,725 bytes, sha256 646f8bc3…2db384a1b). Needs ultralytics >= 8.4.
  AGPL-3.0, like YOLO11: an Ultralytics Enterprise licence is needed to ship it in a closed product.
- Comparison, 30 Dec 2026 (eval/cases.json, 50 cases at 3 and 5 fps = 100 checks; speed = median per frame on the
  Mac GPU, 1280×720, detector + tracker, no add-ons):

  | Detector | Licence | Checks passed | Speed |
  |---|---|---|---|
  | YOLO11s | AGPL-3.0 | 100/100 | 16.7 ms |
  | YOLO26s | AGPL-3.0 | 97/100 | 16.8 ms |
  | RF-DETR Small, Ultralytics ByteTrack | Apache 2.0 (tracker AGPL) | 100/100 | 36.0 ms |
  | RF-DETR Medium | Apache 2.0 | 97/100 | 45.3 ms |

  The misses: the forklift on the lift-zone clip is a weak "truck" (no COCO forklift class), and a real oncoming car
  that clips a loosely drawn lane on the highway clip (YOLO11s missed that car). YOLO26s's third miss is 0.08 s early.
- `models/yolo11s.pt`: the earlier default, kept for comparison (`Detector(weights=HERE / 'models' / 'yolo11s.pt')`).
- Classes reported: person, bicycle, car, motorcycle, bus, truck, boat, cell phone.
- Add-on models (`Detector(addons=['fire'])`, list in `detector.py` `ADDONS`), run on the same image without tracking;
  their objects get negative ids unique only within the frame:
  - `fire`: `models/dfire-yolov8n.pt`, YOLOv8n on the D-Fire dataset → `fire`, `smoke`;
  - `ppe`: `models/ppe.pt`, SafeSight PPE YOLOv8s from Hugging Face (`killuminati1/construction-ppe-yolov8`,
    19 classes; `Hard_hat`, `No-Helmet`, `Vest`, `No-Vest` are used). Testing only: its training data sources are
    not named. Any YOLO model whose class names include helmet / hard hat / head / vest / no-helmet / no-vest can
    replace it. A missing add-on stops the run with a clear message.
    A **hi-vis colour check** (`hivis.py`, on by default, `Detector(hivis_check=False)` to turn off) turns a "vest"
    with under 4 % fluorescent yellow / lime / orange pixels into "no vest" (the model calls a white shirt and tie
    a vest). Not judged in dark scenes (frame median brightness under 60) or on boxes under 10 px.
- Tracker: ByteTrack (`tracker.yaml`), tuned for 3–8 analysed frames a second.
- Device: Apple GPU (`mps`) when present, else CPU. Pass `device='cuda'` on an NVIDIA machine.
