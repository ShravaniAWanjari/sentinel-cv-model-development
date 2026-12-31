# Inference timing on this Mac

Apple M5, 24 GB, macOS 26.5 · torch 2.14.1 · ultralytics 8.3.221 · YOLO11s + ByteTrack, imgsz 960 · run 2026-12-28 14:32

Per analysed frame, mean ms (p95 in brackets). *Total* is the whole pipeline per frame; *max fps* is how many frames a second one stream could take; *× real time* is max fps over the test rate (above 1 keeps up).

| Rule | Use case | Clip | fps | Device | Frames | Objects/frame | Decode | Detect + track | Rule | Annotate | Total | Max fps | × real time |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Restricted zone / perimeter intrusion | FE-OP-01 | Restricted-Area-Dock_Worker | 3 | mps | 27 | 1.0 | 9.5 (10.1) | 21.6 (26.7) | 0.012 (0.020) | 1.7 (1.9) | 32.9 | 30.4 | 10.1 |
| Restricted zone / perimeter intrusion | FE-OP-01 | Restricted-Area-Dock_Worker | 5 | mps | 47 | 1.0 | 5.7 (6.0) | 21.9 (24.0) | 0.011 (0.013) | 1.7 (1.8) | 29.2 | 34.2 | 6.8 |
| Pedestrian–vehicle / equipment proximity (man–machine) | FE-OP-09 | Vehicle person proximity | 3 | mps | 27 | 2.9 | 9.6 (9.8) | 25.2 (31.1) | 0.015 (0.026) | 0.8 (1.1) | 35.6 | 28.1 | 9.4 |
| Pedestrian–vehicle / equipment proximity (man–machine) | FE-OP-09 | Vehicle person proximity | 5 | mps | 47 | 3.0 | 5.7 (6.0) | 27.6 (33.7) | 0.014 (0.020) | 0.9 (1.0) | 34.2 | 29.3 | 5.9 |
| Vehicle speeding | FE-OP-10 | Parking lot | 3 | mps | 27 | 19.0 | 9.5 (9.6) | 47.1 (49.0) | 0.080 (0.084) | 2.1 (2.1) | 58.8 | 17.0 | 5.7 |
| Vehicle speeding | FE-OP-10 | Parking lot | 5 | mps | 47 | 19.2 | 5.8 (6.3) | 56.4 (69.5) | 0.086 (0.096) | 2.1 (2.3) | 64.5 | 15.5 | 3.1 |
| Vehicle speeding – aisle (car-length scale) | FE-OP-10 | highway lane | 3 | mps | 27 | 1.6 | 9.6 (9.8) | 24.4 (27.9) | 0.026 (0.036) | 1.8 (1.9) | 35.8 | 28.0 | 9.3 |
| Vehicle speeding – aisle (car-length scale) | FE-OP-10 | highway lane | 5 | mps | 47 | 1.7 | 5.9 (6.8) | 25.1 (32.4) | 0.026 (0.040) | 1.9 (2.2) | 32.9 | 30.3 | 6.1 |
| Restricted zone / perimeter intrusion | FE-OP-01 | highway lane | 3 | mps | 27 | 1.6 | 9.7 (10.1) | 26.4 (35.5) | 0.018 (0.032) | 1.9 (2.1) | 38.0 | 26.3 | 8.8 |
| Restricted zone / perimeter intrusion | FE-OP-01 | highway lane | 5 | mps | 47 | 1.7 | 6.0 (7.1) | 25.3 (30.1) | 0.016 (0.020) | 1.9 (2.2) | 33.2 | 30.1 | 6.0 |
| Unauthorised parking / stopped vehicle | FE-OP-14 | Parking lot | 3 | mps | 27 | 19.0 | 9.8 (10.4) | 56.3 (66.9) | 0.106 (0.126) | 2.1 (2.2) | 68.2 | 14.7 | 4.9 |
| Unauthorised parking / stopped vehicle | FE-OP-14 | Parking lot | 5 | mps | 47 | 19.2 | 5.9 (6.7) | 56.3 (67.4) | 0.104 (0.116) | 2.1 (2.4) | 64.4 | 15.5 | 3.1 |
| Workforce movement / common paths | FE-OP-20 | Dock area | 3 | mps | 57 | 13.9 | 10.2 (11.2) | 53.0 (62.3) | 0.043 (0.052) | 1.2 (1.6) | 64.4 | 15.5 | 5.2 |
| Workforce movement / common paths | FE-OP-20 | Dock area | 5 | mps | 97 | 14.7 | 6.3 (7.7) | 54.3 (66.4) | 0.044 (0.053) | 1.2 (1.7) | 61.9 | 16.2 | 3.2 |
| Workforce movement / common paths | FE-OP-20 | Dock area | 5 | cpu | 97 | 14.7 | 5.8 (6.4) | 91.1 (100.6) | 0.041 (0.050) | 1.1 (1.4) | 98.1 | 10.2 | 2.0 |

**End-of-clip report (FE-OP-20)**, once per clip:

- Dock area at 3 fps: finish() 12.3 ms, report pictures (frame, occluder cut-out with yolo11s-seg, thumbnail) 167.3 ms
- Dock area at 5 fps: finish() 19.5 ms, report pictures (frame, occluder cut-out with yolo11s-seg, thumbnail) 110.4 ms

**Where the detection time goes** (per frame, 5 fps sample, GPU synchronised):

| Clip | Model forward | NMS on GPU | NMS on CPU (incl. copy) |
|---|---|---|---|
| Restricted-Area-Dock_Worker | 15.4 ms | 3.3 ms | 0.9 ms |
| Vehicle person proximity | 14.0 ms | 6.8 ms | 0.8 ms |
| Parking lot | 13.2 ms | 32.1 ms | 1.5 ms |
| highway lane | 19.2 ms | 6.9 ms | 0.9 ms |
| Dock area | 13.3 ms | 24.6 ms | 1.1 ms |

**Summary**

- Detect + track on MPS: 21.6–56.4 ms a frame; it grows with the number of objects because non-max suppression runs on the GPU (see above).
- Rule logic: 0.011–0.106 ms a frame, under 0.2% of the pipeline.
- First frame of a run (loads the model): 200.4 ms on average.
- Streams one Mac could run at once, whole pipeline, no batching: quiet scenes (34.0 ms a frame) about 5 at 5 fps / 9 at 3 fps; busy scenes (63.7 ms) about 3 at 5 fps / 5 at 3 fps.

**Not timed** (the rule cannot start on its clip):

- Wrong direction / counterflow (FE-OP-11) on NIght-trucks-NoPeople: FE-OP-11 measures in metres: set up the ground for this camera first (Clips, Ground button)
