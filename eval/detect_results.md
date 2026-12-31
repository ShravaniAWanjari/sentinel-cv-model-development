# Detector evaluation against human labels

Written by `eval/detect_eval.py` on 30 Dec 2026. YOLO models at imgsz 960 (as Sentinel runs them), RF-DETR at its own resolution. Numbers are percentages unless marked.

## COCO val2017 (5000 photos, our 8 classes)

| Model | mAP50-95 | mAP50 | mAP75 | AP small | AP medium | AP large | AR100 | P @0.25 | R @0.25 | F1 @0.25 | P @0.4 | R @0.4 | F1 @0.4 | false boxes / photo @0.25 | ms / photo | params (M) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 45.3 | 68.3 | 48.0 | 29.0 | 52.9 | 60.8 | 59.1 | 77.1 | 73.0 | 75.0 | 85.6 | 65.0 | 73.9 | 0.64 | 20.1 | 9.5 |
| yolo26s | 44.9 | 70.5 | 45.4 | 30.5 | 53.5 | 58.6 | 59.9 | 78.1 | 74.1 | 76.0 | 86.5 | 66.1 | 74.9 | 0.62 | 20.4 | 10.0 |
| yolo26m | 47.2 | 73.4 | 47.5 | 35.6 | 57.0 | 57.7 | 62.0 | 77.4 | 77.4 | 77.4 | 85.5 | 69.9 | 76.9 | 0.67 | 57.1 | 21.9 |
| rfdetr-small | 51.7 | 74.1 | 54.7 | 28.3 | 58.0 | 79.0 | 67.8 | 59.6 | 82.4 | 69.2 | 82.1 | 72.4 | 76.9 | 1.65 | 35.7 | 32.1 |
| rfdetr-small@640 | 54.0 | 76.1 | 57.5 | 32.0 | 59.7 | 79.9 | 70.4 | 59.6 | 84.8 | 70.0 | 82.0 | 74.4 | 78.0 | 1.70 | 50.5 | 32.1 |
| rfdetr-small@768 | 55.8 | 77.9 | 59.7 | 35.3 | 62.0 | 79.3 | 72.6 | 60.4 | 86.1 | 71.0 | 82.4 | 75.8 | 79.0 | 1.66 | 72.1 | 32.1 |

Per class, mAP50-95 / mAP50 (boxes in the set):

| Class | boxes | yolo11s | yolo26s | yolo26m | rfdetr-small | rfdetr-small@640 | rfdetr-small@768 |
|---|---|---|---|---|---|---|---|
| person | 10777 | 59.9 / 85.7 | 60.6 / 86.7 | 61.9 / 88.4 | 61.2 / 85.6 | 63.6 / 87.4 | 65.4 / 88.7 |
| bicycle | 314 | 36.8 / 61.2 | 36.6 / 63.6 | 40.5 / 67.1 | 39.9 / 65.9 | 42.4 / 68.1 | 44.6 / 69.7 |
| car | 1918 | 49.1 / 72.7 | 50.2 / 74.4 | 54.1 / 78.0 | 50.0 / 75.2 | 53.4 / 78.5 | 55.9 / 80.7 |
| motorcycle | 367 | 47.5 / 78.5 | 45.6 / 78.9 | 47.3 / 80.7 | 55.1 / 80.6 | 56.0 / 80.2 | 57.6 / 81.1 |
| bus | 283 | 64.6 / 81.4 | 58.3 / 82.8 | 58.0 / 85.0 | 76.0 / 88.6 | 76.6 / 89.8 | 78.9 / 91.3 |
| truck | 414 | 36.5 / 54.2 | 35.6 / 55.2 | 37.6 / 57.4 | 48.5 / 65.3 | 50.4 / 66.3 | 52.4 / 68.9 |
| boat | 424 | 30.5 / 56.7 | 32.5 / 63.1 | 33.4 / 64.8 | 37.8 / 65.2 | 40.6 / 66.6 | 40.6 / 69.8 |
| cell phone | 262 | 37.9 / 56.4 | 39.6 / 59.1 | 44.4 / 66.0 | 44.9 / 66.7 | 49.3 / 71.7 | 50.9 / 73.4 |

Per class, precision / recall / F1 at confidence 0.4 (the threshold most rules use), IoU 0.5:

| Class | yolo11s | yolo26s | yolo26m | rfdetr-small | rfdetr-small@640 | rfdetr-small@768 |
|---|---|---|---|---|---|---|
| person | 86.9 / 69.1 / 77.0 | 87.7 / 70.4 / 78.1 | 86.6 / 73.6 / 79.6 | 84.0 / 75.3 / 79.4 | 83.6 / 77.1 / 80.3 | 84.0 / 78.4 / 81.1 |
| bicycle | 80.7 / 43.9 / 56.9 | 85.1 / 41.7 / 56.0 | 84.5 / 48.7 / 61.8 | 82.8 / 56.7 / 67.3 | 84.5 / 57.3 / 68.3 | 80.5 / 58.0 / 67.4 |
| car | 82.2 / 57.9 / 67.9 | 82.9 / 59.3 / 69.1 | 83.0 / 64.7 / 72.7 | 76.4 / 67.0 / 71.4 | 76.8 / 70.2 / 73.3 | 77.3 / 72.7 / 75.0 |
| motorcycle | 88.7 / 59.9 / 71.5 | 88.9 / 59.1 / 71.0 | 90.6 / 62.9 / 74.3 | 81.4 / 68.1 / 74.2 | 84.0 / 67.3 / 74.7 | 81.5 / 68.4 / 74.4 |
| bus | 89.4 / 74.2 / 81.1 | 88.5 / 76.3 / 82.0 | 86.7 / 78.4 / 82.4 | 87.5 / 81.3 / 84.2 | 86.4 / 83.4 / 84.9 | 88.1 / 84.1 / 86.1 |
| truck | 73.5 / 44.2 / 55.2 | 72.0 / 42.8 / 53.6 | 71.9 / 50.0 / 59.0 | 68.6 / 53.4 / 60.1 | 68.6 / 57.0 / 62.3 | 71.0 / 56.8 / 63.1 |
| boat | 77.2 / 37.5 / 50.5 | 84.3 / 38.0 / 52.4 | 81.6 / 41.7 / 55.2 | 72.3 / 57.3 / 63.9 | 72.4 / 58.7 / 64.8 | 76.0 / 60.4 / 67.3 |
| cell phone | 69.5 / 46.9 / 56.0 | 72.2 / 48.5 / 58.0 | 72.6 / 58.8 / 65.0 | 74.6 / 60.7 / 66.9 | 78.4 / 66.4 / 71.9 | 77.0 / 66.4 / 71.3 |

Best F1 and the confidence threshold that gives it:

| Class | yolo11s | yolo26s | yolo26m | rfdetr-small | rfdetr-small@640 | rfdetr-small@768 |
|---|---|---|---|---|---|---|
| person | 78.1 at 0.30 | 79.0 at 0.30 | 80.1 at 0.30 | 79.4 at 0.40 | 80.3 at 0.45 | 81.3 at 0.45 |
| car | 69.5 at 0.30 | 70.9 at 0.25 | 73.9 at 0.30 | 71.8 at 0.45 | 73.3 at 0.40 | 75.1 at 0.45 |
| truck | 57.4 at 0.30 | 57.2 at 0.20 | 60.5 at 0.35 | 60.1 at 0.40 | 62.3 at 0.40 | 63.1 at 0.35 |

## Forklift set (421 photos, 415 people, 458 forklifts)

Forklift is not a COCO class; "covered" = a car, truck or bus box overlaps it by IoU 0.5 or more.

| Model | person mAP50-95 | person mAP50 | person P / R / F1 @0.4 | forklifts covered @0.25 | forklifts covered @0.4 | labelled as |
|---|---|---|---|---|---|---|
| yolo11s | 49.9 | 77.9 | 90.7 / 68.0 / 77.7 | 50.0 | 38.6 | truck 212, bus 14, car 3 |
| yolo26s | 52.8 | 81.8 | 91.7 / 72.3 / 80.9 | 58.5 | 43.7 | truck 256, bus 9, car 3 |
| yolo26m | 54.5 | 82.3 | 87.4 / 73.5 / 79.8 | 56.8 | 40.2 | truck 247, bus 10, car 3 |
| rfdetr-small | 58.8 | 86.3 | 82.3 / 81.9 / 82.1 | 80.3 | 61.4 | truck 363, car 5 |
| rfdetr-small@640 | 60.6 | 88.0 | 83.5 / 84.1 / 83.8 | 79.5 | 60.9 | truck 359, car 4, bus 1 |
| rfdetr-small@768 | 59.9 | 87.5 | 83.2 / 83.6 / 83.4 | 78.8 | 60.0 | truck 356, car 5 |

## MOT17-09 street (88 frames at 5 fps, 891 person boxes)

Detection (people):

| Model | mAP50-95 | mAP50 | P / R / F1 @0.25 | P / R / F1 @0.4 | recall, under 25% visible | 25–50% | over 50% |
|---|---|---|---|---|---|---|---|
| yolo11s | 44.6 | 73.0 | 81.9 / 72.8 / 77.1 | 91.3 / 71.6 / 80.3 | 51.5 | 77.5 | 98.3 |
| yolo26s | 45.7 | 74.5 | 85.3 / 73.5 / 79.0 | 91.2 / 72.5 / 80.8 | 52.7 | 75.5 | 98.3 |
| yolo26m | 46.4 | 74.8 | 85.1 / 74.1 / 79.2 | 90.4 / 73.1 / 80.8 | 54.2 | 76.5 | 98.3 |
| rfdetr-small | 45.6 | 75.4 | 78.3 / 73.1 / 75.6 | 91.2 / 70.6 / 79.6 | 52.7 | 75.5 | 97.9 |
| rfdetr-small@640 | 47.5 | 77.0 | 76.8 / 74.9 / 75.8 | 91.6 / 72.3 / 80.8 | 54.5 | 79.4 | 97.9 |
| rfdetr-small@768 | 48.1 | 77.1 | 73.4 / 75.2 / 74.3 | 91.6 / 74.2 / 82.0 | 53.4 | 77.5 | 98.3 |

Tracking, with the tracker each detector runs with in Sentinel (YOLO: Ultralytics ByteTrack; RF-DETR: Roboflow trackers ByteTrack), same settings:

| Model | MOTA | IDF1 | ID precision | ID recall | ID switches | fragmentations | mostly tracked | mostly lost | people |
|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 50.2 | 57.4 | 68.8 | 49.3 | 57 | 52 | 7 | 4 | 26 |
| yolo26s | 53.8 | 57.6 | 69.4 | 49.2 | 70 | 56 | 6 | 4 | 26 |
| yolo26m | 52.9 | 54.4 | 64.8 | 46.9 | 66 | 54 | 5 | 3 | 26 |
| rfdetr-small | 54.7 | 61.6 | 70.8 | 54.5 | 51 | 51 | 10 | 3 | 26 |
| rfdetr-small@640 | 53.9 | 58.0 | 65.2 | 52.2 | 47 | 49 | 12 | 4 | 26 |
| rfdetr-small@768 | 53.8 | 62.2 | 69.3 | 56.5 | 51 | 57 | 10 | 3 | 26 |

## Loose matching and foot point (confidence 0.4)

IoU 0.5 is the standard match. IoU 0.3 and "centre inside" (the predicted box centre falls inside the labelled box) forgive boxes that are found but drawn a little off. The foot point is the bottom-centre of the box, the point the zone, walkway, line and stop-line rules test; its error is measured on the centre-inside pairs, as a share of the labelled box height (and in pixels).

**COCO people** (10777 labelled boxes)

| Model | recall IoU 0.5 | recall IoU 0.3 | recall centre-inside | precision centre-inside | foot error median | foot error p90 | feet within 10% of height | within 25% | foot error median px |
|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 69.1 | 71.0 | 71.0 | 93.8 | 2.5% | 14.3% | 84.8 | 94.6 | 2.8 |
| yolo26s | 70.4 | 72.1 | 72.1 | 94.3 | 2.6% | 15.1% | 83.9 | 95.0 | 2.7 |
| yolo26m | 73.6 | 75.4 | 75.3 | 93.4 | 2.5% | 16.1% | 83.4 | 94.8 | 2.5 |
| rfdetr-small | 75.3 | 78.2 | 78.3 | 92.4 | 2.6% | 15.8% | 83.4 | 94.1 | 2.8 |
| rfdetr-small@640 | 77.2 | 79.7 | 79.9 | 91.5 | 2.4% | 14.6% | 84.7 | 94.5 | 2.6 |
| rfdetr-small@768 | 78.5 | 81.1 | 81.2 | 92.0 | 2.4% | 14.3% | 85.1 | 94.5 | 2.5 |

Recall by labelled height, IoU 0.5 → centre-inside:

| Model | under 50 px tall (3679) | 50–150 px (3690) | over 150 px (3408) |
|---|---|---|---|
| yolo11s | 41.4 → 42.9 | 76.7 → 78.8 | 90.7 → 92.8 |
| yolo26s | 42.5 → 43.8 | 77.9 → 80.2 | 92.4 → 94.0 |
| yolo26m | 48.6 → 50.0 | 80.8 → 83.0 | 92.9 → 94.4 |
| rfdetr-small | 47.9 → 52.5 | 83.6 → 86.2 | 96.1 → 97.5 |
| rfdetr-small@640 | 51.9 → 55.7 | 85.1 → 87.9 | 95.8 → 97.2 |
| rfdetr-small@768 | 55.6 → 59.6 | 85.3 → 87.8 | 95.8 → 97.3 |

**COCO cars, trucks, buses** (2615 labelled boxes)

| Model | recall IoU 0.5 | recall IoU 0.3 | recall centre-inside | precision centre-inside | foot error median | foot error p90 | feet within 10% of height | within 25% | foot error median px |
|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 60.4 | 62.1 | 62.3 | 90.3 | 4.2% | 21.3% | 75.6 | 91.7 | 1.9 |
| yolo26s | 61.5 | 63.1 | 63.1 | 89.9 | 4.5% | 23.0% | 74.1 | 91.3 | 1.9 |
| yolo26m | 66.7 | 68.3 | 68.2 | 88.8 | 4.3% | 22.3% | 74.7 | 92.0 | 1.7 |
| rfdetr-small | 69.9 | 73.0 | 73.0 | 85.5 | 4.7% | 24.7% | 71.8 | 90.2 | 2.2 |
| rfdetr-small@640 | 72.9 | 75.8 | 75.8 | 84.9 | 4.4% | 23.5% | 75.2 | 90.6 | 2.0 |
| rfdetr-small@768 | 74.6 | 77.4 | 77.4 | 85.6 | 4.3% | 23.0% | 75.3 | 91.3 | 1.9 |

Recall by labelled height, IoU 0.5 → centre-inside:

| Model | under 50 px tall (1696) | 50–150 px (601) | over 150 px (318) |
|---|---|---|---|
| yolo11s | 50.9 → 53.0 | 78.9 → 80.0 | 76.4 → 78.6 |
| yolo26s | 51.2 → 53.3 | 78.9 → 79.5 | 83.3 → 84.6 |
| yolo26m | 57.2 → 59.0 | 83.4 → 84.2 | 85.5 → 87.4 |
| rfdetr-small | 59.8 → 63.8 | 86.9 → 89.2 | 91.2 → 91.8 |
| rfdetr-small@640 | 63.6 → 67.2 | 89.0 → 90.8 | 92.1 → 93.1 |
| rfdetr-small@768 | 66.3 → 69.8 | 89.0 → 91.0 | 91.2 → 92.5 |

**Forklift set, people** (415 labelled boxes)

| Model | recall IoU 0.5 | recall IoU 0.3 | recall centre-inside | precision centre-inside | foot error median | foot error p90 | feet within 10% of height | within 25% | foot error median px |
|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 68.0 | 71.1 | 71.8 | 95.8 | 3.9% | 20.9% | 78.5 | 92.6 | 5.0 |
| yolo26s | 72.3 | 74.5 | 74.7 | 94.8 | 3.6% | 18.3% | 79.0 | 94.5 | 4.2 |
| yolo26m | 73.5 | 77.3 | 77.8 | 92.6 | 3.4% | 23.0% | 78.9 | 91.6 | 3.9 |
| rfdetr-small | 81.9 | 86.0 | 86.7 | 87.2 | 3.6% | 20.1% | 80.0 | 93.3 | 3.7 |
| rfdetr-small@640 | 84.1 | 87.5 | 88.4 | 87.8 | 3.5% | 19.9% | 78.2 | 93.2 | 3.5 |
| rfdetr-small@768 | 83.6 | 87.7 | 88.2 | 87.8 | 3.6% | 20.5% | 78.7 | 92.1 | 3.3 |

Recall by labelled height, IoU 0.5 → centre-inside:

| Model | under 50 px tall (77) | 50–150 px (216) | over 150 px (122) |
|---|---|---|---|
| yolo11s | 18.2 → 20.8 | 75.0 → 80.6 | 86.9 → 88.5 |
| yolo26s | 23.4 → 26.0 | 79.2 → 81.9 | 91.0 → 92.6 |
| yolo26m | 23.4 → 32.5 | 81.9 → 84.7 | 90.2 → 94.3 |
| rfdetr-small | 46.8 → 54.5 | 87.5 → 92.6 | 94.3 → 96.7 |
| rfdetr-small@640 | 45.5 → 53.2 | 92.6 → 96.3 | 93.4 → 96.7 |
| rfdetr-small@768 | 48.1 → 55.8 | 90.7 → 94.9 | 93.4 → 96.7 |

**Forklift set, forklifts (any vehicle box)** (458 labelled boxes)

| Model | recall IoU 0.5 | recall IoU 0.3 | recall centre-inside | precision centre-inside | foot error median | foot error p90 | feet within 10% of height | within 25% | foot error median px |
|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 38.4 | 43.7 | 45.6 | 64.3 | 13.9% | 31.8% | 39.7 | 81.3 | 43.0 |
| yolo26s | 43.7 | 46.9 | 49.6 | 59.1 | 12.9% | 29.6% | 40.1 | 85.5 | 41.6 |
| yolo26m | 40.2 | 44.5 | 49.3 | 53.8 | 15.4% | 38.6% | 36.7 | 78.3 | 49.0 |
| rfdetr-small | 61.4 | 64.4 | 67.7 | 58.6 | 4.9% | 25.3% | 63.5 | 89.4 | 14.0 |
| rfdetr-small@640 | 60.7 | 63.5 | 67.2 | 58.6 | 5.4% | 28.8% | 62.3 | 87.3 | 15.1 |
| rfdetr-small@768 | 59.8 | 63.5 | 66.8 | 58.4 | 5.1% | 28.9% | 63.4 | 86.3 | 15.0 |

Recall by labelled height, IoU 0.5 → centre-inside:

| Model | under 50 px tall (1) | 50–150 px (55) | over 150 px (402) |
|---|---|---|---|
| yolo11s | 0.0 → 0.0 | 25.5 → 29.1 | 40.3 → 48.0 |
| yolo26s | 0.0 → 0.0 | 21.8 → 30.9 | 46.8 → 52.2 |
| yolo26m | 0.0 → 0.0 | 25.5 → 32.7 | 42.3 → 51.7 |
| rfdetr-small | 0.0 → 0.0 | 38.2 → 43.6 | 64.7 → 71.1 |
| rfdetr-small@640 | 0.0 → 0.0 | 38.2 → 40.0 | 63.9 → 71.1 |
| rfdetr-small@768 | 0.0 → 0.0 | 38.2 → 45.5 | 62.9 → 69.9 |

**MOT17-09 people** (891 labelled boxes)

| Model | recall IoU 0.5 | recall IoU 0.3 | recall centre-inside | precision centre-inside | foot error median | foot error p90 | feet within 10% of height | within 25% | foot error median px |
|---|---|---|---|---|---|---|---|---|---|
| yolo11s | 71.6 | 74.7 | 76.1 | 98.3 | 2.7% | 8.7% | 92.8 | 98.1 | 8.4 |
| yolo26s | 72.5 | 76.3 | 77.9 | 99.1 | 2.7% | 9.1% | 91.6 | 97.8 | 8.4 |
| yolo26m | 73.1 | 77.2 | 79.2 | 99.2 | 2.7% | 9.3% | 91.4 | 97.6 | 8.6 |
| rfdetr-small | 70.6 | 75.1 | 76.2 | 98.8 | 2.8% | 9.6% | 90.4 | 98.5 | 9.0 |
| rfdetr-small@640 | 72.3 | 75.9 | 77.6 | 99.0 | 2.8% | 9.5% | 90.6 | 97.8 | 8.7 |
| rfdetr-small@768 | 74.2 | 78.0 | 79.9 | 99.3 | 2.7% | 9.4% | 90.9 | 98.0 | 8.6 |

Recall by labelled height, IoU 0.5 → centre-inside:

| Model | under 50 px tall (0) | 50–150 px (31) | over 150 px (860) |
|---|---|---|---|
| yolo11s | — → — | 64.5 → 64.5 | 71.9 → 76.5 |
| yolo26s | — → — | 67.7 → 67.7 | 72.7 → 78.3 |
| yolo26m | — → — | 67.7 → 67.7 | 73.3 → 79.7 |
| rfdetr-small | — → — | 61.3 → 61.3 | 70.9 → 76.7 |
| rfdetr-small@640 | — → — | 64.5 → 64.5 | 72.6 → 78.0 |
| rfdetr-small@768 | — → — | 67.7 → 67.7 | 74.4 → 80.3 |
