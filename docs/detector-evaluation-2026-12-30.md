# Detector evaluation: YOLO11s, YOLO26s, YOLO26m, RF-DETR Small

30 Dec 2026, on the MacBook Pro (Apple GPU, MPS). Full tables: `eval/detect_results.md` (written by
`eval/detect_eval.py`); rule results: `eval/results.md` (written by `eval/run_cases.py`).

## Verdict

**RF-DETR Small is the best overall choice for Sentinel**, and the only one of the four that can ship in a closed
product without a paid licence.

- Highest COCO mAP50-95 on our 8 classes (51.7, against 44.9–47.2), and clearly better on trucks (+11 points),
  buses (+12 to +18 points), motorcycles, boats and phones.
- Covers 80% of forklifts with a vehicle box, against 50–59% for the YOLOs. This matters for the lift-zone and
  proximity rules, because COCO has no forklift class.
- Best tracking on the MOT17 street (IDF1 61.6, fewest ID switches, most people tracked through the whole sequence).
- About twice as slow as YOLO26s (36 ms against 17 ms a frame), still about 27 frames a second on the Mac.

Two weaknesses to plan for:

- **Small objects**: AP small 28.3, the lowest of the four (YOLO26m 35.6). RF-DETR Small looks at the picture at
  512 px, YOLO at 960 px. Distant people at the edge of a yard are the risk. RF-DETR accepts a larger input size;
  that is the next thing to try.
- **More false boxes at low confidence**: 1.65 a photo at confidence 0.25 (YOLOs about 0.65). At 0.4, which most
  rules use, its precision is back in line (82% against 86%). Rules should keep a 0.35–0.4 threshold with RF-DETR.

**YOLO26m** is the most accurate YOLO (best person, car and bicycle scores, best small-object score) but is the
slowest of the four (44 ms) and AGPL. **YOLO26s** is a small step up from YOLO11s in recall and F1 at the same
speed, but not in mAP50-95, and its weaker forklift detection cost it the lift-zone rule check.

## At a glance

| | YOLO11s | YOLO26s | YOLO26m | RF-DETR Small |
|---|---|---|---|---|
| Licence | AGPL-3.0 | AGPL-3.0 | AGPL-3.0 | **Apache 2.0** |
| Parameters | 9.5 M | 10.0 M | 21.9 M | 32.1 M |
| Speed, Sentinel pipeline (detector + tracker, 1280×720) | 16.6 ms | 16.8 ms | 43.5 ms | 35.9 ms |
| **Rule checks passed** (50 clip cases × 3 and 5 fps) | 100/100 | 97/100 | 98/100 | 98/100 (Apache tracker) |
| **COCO mAP50-95** (our 8 classes) | 45.3 | 44.9 | 47.2 | **51.7** |
| COCO mAP50 | 68.3 | 70.5 | 73.4 | **74.1** |
| COCO AP small / medium / large | 29.0 / 52.9 / 60.8 | 30.5 / 53.5 / 58.6 | **35.6** / 57.0 / 57.7 | 28.3 / **58.0** / **79.0** |
| COCO precision / recall / F1 at 0.4 | 85.6 / 65.0 / 73.9 | 86.5 / 66.1 / 74.9 | 85.5 / 69.9 / 76.9 | 82.1 / **72.4** / **76.9** |
| False boxes per photo at 0.25 | 0.64 | 0.62 | 0.67 | 1.65 |
| Forklift set: person mAP50-95 | 49.9 | 52.8 | 54.5 | **58.8** |
| Forklift set: forklifts covered by a vehicle box (0.25 / 0.4) | 50.0 / 38.6 | 58.5 / 43.7 | 56.8 / 40.2 | **80.3 / 61.4** |
| MOT17 street: person mAP50-95 | 44.6 | 45.7 | **46.4** | 45.6 |
| MOT17 street: MOTA / IDF1 | 50.2 / 57.4 | 53.8 / 57.6 | 52.9 / 54.4 | **54.7 / 61.6** |
| MOT17 street: ID switches (fewer is better) | 57 | 70 | 66 | **51** |

Percentages except where marked. Bold is the best in the row.

## RF-DETR Small at larger input sizes (follow-up, same day)

RF-DETR Small looks at the picture at 512 px by default. It accepts larger inputs without retraining
(`RFDetrDetector('small', input_px=640)`), which should help small, distant objects.

| | 512 px (default) | 640 px | 768 px | YOLO26m, for reference |
|---|---|---|---|---|
| Speed, Sentinel pipeline | 35.7 ms | 51.0 ms | 81.0 ms | 43.5 ms |
| Rule checks passed | 98/100 | 98/100 | 96/100 | 98/100 |
| COCO mAP50-95 | 51.7 | 54.0 | **55.8** | 47.2 |
| COCO AP small | 28.3 | 32.0 | 35.3 | **35.6** |
| COCO precision / recall / F1 at 0.4 | 82.1 / 72.4 / 76.9 | 82.0 / 74.4 / 78.0 | 82.4 / **75.8** / **79.0** | 85.5 / 69.9 / 76.9 |
| COCO person / car / truck / cell phone mAP50-95 | 61.2 / 50.0 / 48.5 / 44.9 | 63.6 / 53.4 / 50.4 / 49.3 | **65.4 / 55.9 / 52.4 / 50.9** | 61.9 / 54.1 / 37.6 / 44.4 |
| Forklift set: person mAP50-95 | 58.8 | **60.6** | 59.9 | 54.5 |
| Forklifts covered by a vehicle box (0.25) | **80.3** | 79.5 | 78.8 | 56.8 |
| MOT17 street: person mAP50-95 | 45.6 | 47.5 | **48.1** | 46.4 |
| MOT17 street: IDF1 / ID switches | 61.6 / 51 | 58.0 / **47** | **62.2** / 51 | 54.4 / 66 |

- **640 px** gains 2.3 points of mAP and 3.7 points on small objects for 15 ms more a frame, with the same rule
  results as 512 px.
- **768 px** catches up with YOLO26m on small objects and is the most accurate setting on every other measure, but
  costs 81 ms a frame (about 12 frames a second on the Mac) and lost both lift-zone checks: at that size the
  forklift on the pallet clip falls below the rule's 0.4 "truck" confidence, so the alert came late (2.2 s and 6.0 s
  instead of 0.3 s).
- Forklift coverage does not improve with size; it is a class-naming problem (no COCO forklift), not a resolution one.

**Recommendation: 640 px** as the default: better accuracy everywhere, small objects close to YOLO26s/YOLO11s, no rule
regressions, and 51 ms still leaves room for several cameras at 5 fps. 768 px is worth it for cameras that watch
far-away areas, once forklifts have a proper class (a custom or fine-tuned model).

## How much does box misalignment cost? (follow-up, same day)

Standard scores count a detection as correct only if its box overlaps the human box by IoU 0.5. A box that finds the
object but is drawn a little off can fail that. Two extra measures, computed on the same detections at confidence 0.4:

- **Centre-inside recall**: a person counts as found if a predicted box's centre falls inside the human box.
  The gap between IoU 0.5 recall and centre-inside recall is the most misalignment could be costing.
- **Foot-point error**: the rules decide by the bottom-centre of the box (zones, walkways, lines, stop lines). This
  is the distance between the predicted and the human foot point, as a share of the person's height.

| | YOLO11s | YOLO26s | YOLO26m | RF-DETR S 512 | RF-DETR S 640 | RF-DETR S 768 |
|---|---|---|---|---|---|---|
| COCO people: recall IoU 0.5 → centre-inside | 69.1 → 71.0 | 70.4 → 72.1 | 73.6 → 75.3 | 75.3 → 78.3 | 77.2 → 79.9 | 78.5 → 81.2 |
| COCO people under 50 px tall | 41.4 → 42.9 | 42.5 → 43.8 | 48.6 → 50.0 | 47.9 → 52.5 | 51.9 → 55.7 | 55.6 → 59.6 |
| COCO cars, trucks, buses | 60.4 → 62.3 | 61.5 → 63.1 | 66.7 → 68.2 | 69.9 → 73.0 | 72.9 → 75.8 | 74.6 → 77.4 |
| COCO people: foot error, median / feet within 10% of height | 2.5% / 84.8 | 2.6% / 83.9 | 2.5% / 83.4 | 2.6% / 83.4 | 2.4% / 84.7 | 2.4% / 85.1 |
| MOT17 street people: foot error, median (px at 1080p) | 2.7% (8.4) | 2.7% (8.4) | 2.7% (8.6) | 2.8% (9.0) | 2.8% (8.7) | 2.7% (8.6) |
| **Forklifts** (as any vehicle box): foot error, median / within 10% | 13.9% / 39.7 | 12.9% / 40.1 | 15.4% / 36.7 | **4.9% / 63.5** | 5.4% / 62.3 | 5.1% / 63.4 |

What this shows:

1. **Misalignment is a small part of the misses.** Loosening the match adds only 1.5–3 points of recall. Most
   people the models miss are really missed, not found with a slightly wrong box. The IoU 0.5 numbers in this report
   are a fair picture.
2. **RF-DETR's low "AP small" is partly loose boxes, not missed people.** On people under 50 px it gains 4–5 points
   with loose matching, against about 1.5 for the YOLOs, and at confidence 0.4 it actually finds more small people
   than YOLO11s and YOLO26s. Its small boxes are a little sloppier, which the strict mAP50-95 punishes.
3. **Foot points are equally good across models for people**: median error about 2.5% of the person's height (a few
   centimetres on a standing worker), and about 85% of feet within 10% of height. This does not separate the models.
4. **Forklifts are where it matters.** When YOLO calls a forklift a "truck", the box usually covers only part of it:
   the foot point is off by about 14% of its height (about 43 px), against 5% (14 px) for RF-DETR. For the lift-zone
   and proximity rules, which measure distance from the vehicle's foot point, RF-DETR's forklift boxes are much more
   usable.

**Caveat, checked by eye** (`docs/loose-match-examples.jpg`, 12 random small people that pass centre-inside but fail
IoU 0.5; green = human box, red = RF-DETR): about half are the same person with an offset or looser box, the real
"found but a bit off" case. The other half are a box on a neighbour, or one box covering two people in a crowd. So
centre-inside is generous in crowds, and the gaps above are an upper bound on what misalignment costs.

Full tables, including recall by height and by data set: `eval/detect_results.md`, section "Loose matching and foot
point".

## Detected or not (follow-up, same day)

Scored only on whether each object was found, not on how tight the box is (`eval/detected_eval.py`, full tables in
`eval/detected_results.md`). An object counts as found when a detection plainly sits on it: IoU 0.3, or each box's
centre inside the other. This stricter-than-centre-inside rule stops one box over two people counting twice. A second
box on the same object counts as false. Vehicle classes count together (a "truck" on a labelled car is a found vehicle),
and on the forklift set any car, truck or bus box on a forklift counts. Confidence 0.4.

Precision / recall / F1:

| | YOLO11s | YOLO26s | YOLO26m | RF-DETR S 512 | RF-DETR S 640 | RF-DETR S 768 |
|---|---|---|---|---|---|---|
| COCO people | 93.9 / 71.1 / 80.9 | 94.4 / 72.2 / 81.8 | 93.6 / 75.5 / 83.6 | 92.6 / 78.4 / 84.9 | 91.6 / 80.0 / 85.4 | 92.0 / 81.3 / **86.3** |
| COCO vehicles | 90.0 / 62.2 / 73.6 | 90.1 / 63.3 / 74.3 | 89.0 / 68.4 / 77.4 | 85.7 / 73.2 / 78.9 | 85.3 / 76.1 / 80.5 | 85.8 / 77.6 / **81.5** |
| COCO all 8 classes | 92.7 / 67.6 / 78.2 | 93.2 / 68.5 / 79.0 | 92.3 / 72.3 / 81.1 | 90.6 / 76.2 / 82.8 | 90.0 / 78.0 / 83.6 | 90.3 / 79.3 / **84.5** |
| Forklift set, people | 95.2 / 71.3 / 81.5 | 94.5 / 74.5 / 83.3 | 92.6 / 77.8 / 84.6 | 86.7 / 86.3 / 86.5 | 87.1 / 87.7 / 87.4 | 87.8 / 88.2 / **88.0** |
| Forklift set, forklifts | 61.5 / 43.7 / 51.1 | 57.0 / 47.8 / 52.0 | 49.3 / 45.2 / 47.2 | 56.5 / 65.3 / **60.6** | 56.1 / 64.4 / 60.0 | 55.9 / 64.0 / 59.7 |
| MOT17 street, people | 97.1 / 74.9 / 84.5 | 97.6 / 76.4 / 85.7 | 97.5 / 77.3 / 86.2 | 97.8 / 75.2 / 85.0 | 97.3 / 76.0 / 85.3 | 97.5 / 78.1 / **86.7** |

- The ranking is the same as with box-based scores: RF-DETR finds the most objects; the YOLOs make fewer
  false detections. On F1, RF-DETR leads everywhere except the MOT17 street, where all models are within 2 points.
- **These precision numbers are a floor, not the truth.** A "false detection" here means a box with no human label
  under it, and the label sets are incomplete. On the forklift set, for example, real cars and trucks in the background
  are not labelled at all, so every correct car box there counts as false. The review site settles this.

### Review site

`eval/review/` (start with `.venv/bin/python eval/review/server.py`, open http://localhost:8860, or the
"sentinel-review" preview) steps through every unlabelled detection, every missed label, every detection, or whole
images, for any set and model. Keys: **C** real object, **F** false detection, **D** duplicate (detections); **M** real
miss, **B** bad label (missed labels); arrows to move. Marks save to `eval/review/verdicts/` as you go, and the page
shows the scores before and after your marks. For RF-DETR Small: 285 unlabelled boxes on the forklift set, 1,172 on
COCO, 15 on MOT17.

### Checked against what is really in the pictures (all sets, all six models)

Labels miss things, so scores against labels alone are wrong in both directions. Everything doubtful was checked by
eye: every box with no label under it, every label a model missed, and faint boxes (confidence 0.1–0.4) that point at
objects no label and no model caught. On the forklift set and MOT17 this covers everything; the faint boxes under 0.2
were sampled (300 per set). On COCO a random 600 of each kind were checked and scaled up, with 95% ranges.
Code: `eval/verify_pool.py` builds the list, `eval/verified_eval.py` scores; full tables in `eval/verified_results.md`.
The work was split across eight helper agents, with Claude checking 48 random tiles of theirs: 34 of 38 decided calls
agreed, and the helpers leaned towards "real object", so the checked COCO precision may be a little high.

**Objects nobody caught.** The faint-box search found real objects that no label and no model at 0.4 caught:
127 on the forklift set (105 vehicles, mostly background cars, trucks and trailers; 22 people, mostly drivers behind
glass), 21 on MOT17 (one person at the frame edge, seen across many frames) and 72 in the COCO sample, scaling to about
3,800 across COCO. Claude's helpers first counted 136 in the COCO sample; the user checked all of them on the review
site and rejected 64, mostly specks under 16 px, and their answers are used. Of the 72 left, 61 are under
32 px tall: specks in crowds and far backgrounds. So recall below is
also given counting only objects at least 32 px tall, which is what a safety camera needs.

**Bad labels are rare:** 10 of 504 checked on the forklift set (an empty cab, a doorway), none on MOT17, and about 2% on
COCO, almost all printed or on-screen people (posters, photos, TV).

Precision / recall for objects at least 32 px tall, and COCO overall F1 (all sizes, with 95% range):

| Model | Forklift set people | Forklift set vehicles | MOT17 people | COCO people | COCO vehicles | COCO F1 all |
|---|---|---|---|---|---|---|
| YOLO11s | 98 / 69 | 90 / 36 | 97 / 72 | 97 / 74 | 97 / 67 | 68.2 (66–70) |
| YOLO26s | 99 / 73 | 86 / 40 | 98 / 73 | 98 / 75 | 96 / 68 | 68.5 (67–70) |
| YOLO26m | 99 / 78 | 85 / 41 | 97 / 74 | 97 / 78 | 96 / 72 | 71.0 (69–73) |
| RF-DETR Small 512 | 94 / 85 | 90 / 55 | 98 / 72 | 96 / 82 | 95 / 78 | 73.7 (72–76) |
| RF-DETR Small 640 | 94 / 86 | 91 / 55 | 97 / 73 | 97 / 83 | 96 / 79 | 75.0 (73–77) |
| RF-DETR Small 768 | 96 / 87 | 90 / 55 | 98 / 75 | 97 / 83 | 94 / 78 | 75.7 (74–78) |

- **False alarms are rare for every model.** Precision is 85–99% once real unlabelled objects stop counting against it.
- **RF-DETR finds more.** On the forklift set it finds 85–87% of people against 69–78% for YOLO, and on COCO 81–82%
  against 74–78%. MOT17 is the exception: all six find 72–75% of people, because what they miss there is people mostly
  hidden behind someone nearer the camera.
- **"Vehicles" on the forklift set now includes the background cars and trucks nobody labelled**, which every model
  often misses, so this recall (55% for RF-DETR, 36–42% for YOLO) is lower than the forklift-only recall of 75% above.
- **640 px vs 512:** about a point better on most columns; 768 adds little over 640.

Claude's marks are in `eval/review/pool/{set}_claude.json`, and per model in `eval/review/verdicts/claude/`. Check them on
the review site's new page, "Checked items & missed objects" (`/pool`): choose a set and a kind, filter by Claude's
answer, and press Real / Covered / Nothing (or Real / Bad label) on any tile. Your answers go to
`eval/review/pool/{set}_you.json`, and tiles where you differ from Claude are outlined in red.

Of the 15 RF-DETR Small boxes the user also marked on the forklift set, 13 marks agree with Claude's.

## Per class on COCO (mAP50-95)

| Class | boxes | YOLO11s | YOLO26s | YOLO26m | RF-DETR Small | Used by |
|---|---|---|---|---|---|---|
| person | 10,777 | 59.9 | 60.6 | **61.9** | 61.2 | 9 of 13 rules |
| car | 1,918 | 49.1 | 50.2 | **54.1** | 50.0 | vehicle rules |
| truck | 414 | 36.5 | 35.6 | 37.6 | **48.5** | vehicle rules, lift zone |
| bus | 283 | 64.6 | 58.3 | 58.0 | **76.0** | vehicle rules |
| motorcycle | 367 | 47.5 | 45.6 | 47.3 | **55.1** | vehicle rules |
| bicycle | 314 | 36.8 | 36.6 | **40.5** | 39.9 | — |
| boat | 424 | 30.5 | 32.5 | 33.4 | **37.8** | — |
| cell phone | 262 | 37.9 | 39.6 | 44.4 | **44.9** | phone use |

Precision, recall and F1 per class, and the confidence that gives the best F1, are in `eval/detect_results.md`.

## The rule checks that failed

| Model | Case | What happened |
|---|---|---|
| YOLO26s | Worker beside the hanging pallet, 3 fps | Forklift seen as a weak "truck" (0.29–0.57), below the rule's 0.4, so the alert came at 7.0 s instead of 0.3 s |
| YOLO26s | Night truck, lane set the other way, 5 fps | Alert at 3.42 s, 0.08 s before the expected window |
| YOLO26s, YOLO26m, RF-DETR | Car and loader drive the allowed way, 5 fps | A real oncoming car (missed by YOLO11s) clips the lane I drew too loosely: a test-setup fault, not a model fault |
| YOLO26m, RF-DETR + Apache tracker | Forklift and utility truck among workers, 5 fps | Alert at 1.62 s, before the expected 2.5 s start: the window was set by eye for YOLO11s; to be checked on the picture |

## How it was measured

- **Rule checks**: `eval/cases.json`, 50 clips each with an expected first-alert window, run at 3 and 5 fps through
  the real rules. YOLO models with Ultralytics ByteTrack; RF-DETR with Roboflow `trackers` ByteTrack (same settings).
- **COCO val2017**: 5,000 photos, the standard benchmark, downloaded from the COCO S3 bucket (MD5 checked against
  the published values). Scored with pycocotools on the 8 classes Sentinel uses. These are the models' own validation
  photos, so absolute numbers are higher than on our cameras; the comparison between models is what counts.
- **Forklift set**: 421 Roboflow photos (CC BY 4.0) with people and forklifts, none seen by any of the models.
- **MOT17-09**: a street with walking people, 1080p, human-labelled tracks, sampled at 5 fps like Sentinel runs
  (88 frames, 891 person boxes, 26 people). Test use only. Tracking scored with motmetrics.
- YOLO models ran at 960 px as Sentinel runs them (not the 640 px of the published figures; this helps small objects
  and hurts large ones). RF-DETR Small ran at its own 512 px. Precision, recall and F1 use IoU 0.5.
- Speed: median of 200 frames from three of our clips, detector and tracker together, after warm-up.

## Limits

- **Not our cameras.** None of the box-level sets is port CCTV. The planned detection eval set
  (`docs/detection-eval-data-plan.md`) would give the same numbers on our own footage.
- One MOT sequence only; tracking numbers on 26 people move by a few points with small changes.
- RF-DETR ran without Roboflow's inference optimisation, so its speed may improve.
- The fire and PPE add-ons were not part of this comparison; they are unchanged.

## Next steps

1. Done: larger inputs (see above). Still to try: Roboflow's optimised inference mode for speed.
2. Tighten the lane zone in the highway test case, and recheck the forklift-proximity window on the picture.
3. Build eval set E1 from our own clips to get the same metrics on port footage.
