# Scores against what is really in the pictures

Written by `eval/verified_eval.py` on 30 Dec 2026. Every box with no label under it, every label a model missed, and faint boxes that point at objects nobody caught were checked by eye (all of them on the forklift set and MOT17; a random sample on COCO, scaled up, with 95% ranges). Precision / recall / F1 in percent, confidence 0.4; "R≥32px" is recall counting only objects at least 32 px tall.

## Forklift set

What the checked items turned out to be (scaled up from the sample):

- Boxes with no label: 290 ok, 145 dup, 60 fp, 2 ?
- Labels a model missed: 492 miss, 10 bad, 2 ?
- Faint boxes where nothing was caught: 1319 fp, 819 dup, 307 ok, 49 ?

| Model | person | forklift | all |
|---|---|---|---|
| YOLO11s | 97.7 / 59.0 / **73.6** · R≥32px 69.1 (F1 70–77, R≥32 65–74) | 90.5 / 31.1 / **46.3** · R≥32px 35.6 (F1 43–50, R≥32 32–39) | 94.0 / 41.0 / **57.1** · R≥32px 47.7 (F1 55–59, R≥32 45–51) |
| YOLO26s | 98.8 / 62.7 / **76.7** · R≥32px 72.8 (F1 73–80, R≥32 68–77) | 85.7 / 34.8 / **49.5** · R≥32px 40.3 (F1 46–53, R≥32 37–44) | 91.7 / 44.7 / **60.1** · R≥32px 52.1 (F1 58–63, R≥32 49–55) |
| YOLO26m | 98.9 / 67.0 / **79.9** · R≥32px 78.1 (F1 76–83, R≥32 73–83) | 84.5 / 37.6 / **52.0** · R≥32px 41.5 (F1 49–55, R≥32 38–45) | 91.0 / 47.9 / **62.8** · R≥32px 54.7 (F1 60–65, R≥32 52–58) |
| RF-DETR Small 512 | 93.7 / 75.1 / **83.4** · R≥32px 84.5 (F1 80–87, R≥32 79–89) | 89.8 / 50.3 / **64.4** · R≥32px 55.3 (F1 61–68, R≥32 51–60) | 91.5 / 59.0 / **71.8** · R≥32px 65.9 (F1 69–74, R≥32 62–69) |
| RF-DETR Small 640 | 94.3 / 76.5 / **84.5** · R≥32px 86.1 (F1 81–88, R≥32 81–90) | 91.4 / 50.8 / **65.4** · R≥32px 55.5 (F1 62–69, R≥32 51–60) | 92.7 / 59.9 / **72.8** · R≥32px 66.6 (F1 70–75, R≥32 63–70) |
| RF-DETR Small 768 | 95.7 / 77.5 / **85.6** · R≥32px 86.8 (F1 82–89, R≥32 82–91) | 89.9 / 49.8 / **64.1** · R≥32px 54.6 (F1 61–68, R≥32 50–59) | 92.5 / 59.6 / **72.5** · R≥32px 66.3 (F1 70–75, R≥32 63–70) |

Automatic (labels only) for comparison, F1: YOLO11s 65.7; YOLO26s 66.7; YOLO26m 64.6; RF-DETR Small 512 72.4; RF-DETR Small 640 72.5; RF-DETR Small 768 72.7

## MOT17-09 street

What the checked items turned out to be (scaled up from the sample):

- Boxes with no label: 47 dup, 2 fp, 2 ?, 1 ok
- Labels a model missed: 261 miss
- Faint boxes where nothing was caught: 607 dup, 338 fp, 41 ok, 8 ?

| Model | person |
|---|---|
| YOLO11s | 97.1 / 71.5 / **82.4** · R≥32px 71.5 (F1 81–84, R≥32 70–73) |
| YOLO26s | 97.6 / 73.0 / **83.5** · R≥32px 73.0 (F1 82–85, R≥32 71–75) |
| YOLO26m | 97.5 / 73.9 / **84.0** · R≥32px 73.9 (F1 83–85, R≥32 72–76) |
| RF-DETR Small 512 | 97.8 / 71.8 / **82.8** · R≥32px 71.8 (F1 82–84, R≥32 70–74) |
| RF-DETR Small 640 | 97.3 / 72.6 / **83.1** · R≥32px 72.6 (F1 82–84, R≥32 71–74) |
| RF-DETR Small 768 | 97.6 / 74.7 / **84.7** · R≥32px 74.7 (F1 83–86, R≥32 73–77) |

Automatic (labels only) for comparison, F1: YOLO11s 84.5; YOLO26s 85.7; YOLO26m 86.2; RF-DETR Small 512 85.0; RF-DETR Small 640 85.3; RF-DETR Small 768 86.7

## COCO val2017

The user checked 136 of these items on the review site; their answers are used, and differ from Claude's on 64.

What the checked items turned out to be (scaled up from the sample):

- Boxes with no label: 1467 ok, 830 dup, 526 fp, 72 ?
- Labels a model missed: 5674 miss, 241 ?, 100 bad
- Faint boxes where nothing was caught: 16576 fp, 9122 dup, 3753 ok, 1824 ?

| Model | person | vehicle | motorcycle | bicycle | boat | cell phone | all |
|---|---|---|---|---|---|---|---|
| YOLO11s | 97.3 / 55.9 / **71.0** · R≥32px 74.4 (F1 69–73, R≥32 72–78) | 96.6 / 48.1 / **64.2** · R≥32px 67.4 (F1 59–69, R≥32 60–75) | 100.0 / 48.2 / **65.0** · R≥32px 67.1 (F1 52–79, R≥32 56–82) | 100.0 / 41.5 / **58.6** · R≥32px 53.0 (F1 49–70, R≥32 42–69) | 90.3 / 26.0 / **40.4** · R≥32px 47.5 (F1 32–51, R≥32 37–62) | 78.2 / 39.7 / **52.7** · R≥32px 92.6 (F1 40–69, R≥32 83–100) | 96.8 / 52.7 / **68.2** · R≥32px 72.5 (F1 66–70, R≥32 70–75) |
| YOLO26s | 97.9 / 56.1 / **71.4** · R≥32px 75.3 (F1 69–74, R≥32 72–78) | 96.4 / 48.2 / **64.3** · R≥32px 68.1 (F1 59–69, R≥32 60–76) | 96.0 / 46.0 / **62.2** · R≥32px 65.5 (F1 50–76, R≥32 54–80) | 88.2 / 38.7 / **53.8** · R≥32px 51.4 (F1 46–65, R≥32 40–67) | 97.3 / 25.8 / **40.8** · R≥32px 45.4 (F1 32–52, R≥32 35–60) | 90.1 / 45.8 / **60.7** · R≥32px 96.1 (F1 47–79, R≥32 88–100) | 97.3 / 52.8 / **68.5** · R≥32px 73.1 (F1 67–70, R≥32 71–76) |
| YOLO26m | 97.0 / 59.4 / **73.6** · R≥32px 78.3 (F1 71–76, R≥32 75–81) | 95.9 / 51.6 / **67.1** · R≥32px 71.5 (F1 62–72, R≥32 63–79) | 98.1 / 47.3 / **63.8** · R≥32px 64.6 (F1 52–78, R≥32 53–79) | 94.6 / 47.1 / **62.9** · R≥32px 59.2 (F1 54–74, R≥32 48–75) | 89.2 / 29.4 / **44.2** · R≥32px 49.3 (F1 35–55, R≥32 39–64) | 84.2 / 50.9 / **63.5** · R≥32px 86.4 (F1 50–81, R≥32 73–100) | 96.3 / 56.2 / **71.0** · R≥32px 76.1 (F1 69–73, R≥32 74–79) |
| RF-DETR Small 512 | 96.5 / 62.0 / **75.5** · R≥32px 81.5 (F1 73–78, R≥32 79–85) | 95.2 / 57.5 / **71.7** · R≥32px 78.0 (F1 67–77, R≥32 70–87) | 95.1 / 54.0 / **68.9** · R≥32px 72.7 (F1 56–83, R≥32 62–86) | 91.2 / 49.3 / **64.0** · R≥32px 62.0 (F1 56–74, R≥32 51–77) | 88.6 / 46.4 / **60.9** · R≥32px 77.9 (F1 50–74, R≥32 67–90) | 82.5 / 49.7 / **62.1** · R≥32px 93.2 (F1 49–78, R≥32 84–100) | 95.6 / 59.9 / **73.7** · R≥32px 80.4 (F1 72–76, R≥32 78–83) |
| RF-DETR Small 640 | 97.0 / 63.2 / **76.6** · R≥32px 82.7 (F1 74–79, R≥32 80–86) | 95.7 / 59.5 / **73.4** · R≥32px 79.1 (F1 68–78, R≥32 71–87) | 95.0 / 53.8 / **68.7** · R≥32px 72.6 (F1 57–83, R≥32 61–86) | 93.3 / 53.4 / **67.9** · R≥32px 64.7 (F1 60–78, R≥32 53–80) | 89.2 / 49.1 / **63.4** · R≥32px 88.8 (F1 52–77, R≥32 78–98) | 87.9 / 51.1 / **64.6** · R≥32px 86.8 (F1 52–81, R≥32 75–97) | 96.3 / 61.4 / **75.0** · R≥32px 81.7 (F1 73–77, R≥32 79–84) |
| RF-DETR Small 768 | 96.9 / 65.1 / **77.8** · R≥32px 83.3 (F1 75–80, R≥32 80–86) | 93.8 / 59.4 / **72.8** · R≥32px 77.6 (F1 68–78, R≥32 69–86) | 92.4 / 57.2 / **70.6** · R≥32px 75.0 (F1 58–84, R≥32 64–88) | 85.0 / 48.4 / **61.7** · R≥32px 59.8 (F1 54–71, R≥32 48–75) | 89.4 / 49.7 / **63.9** · R≥32px 80.8 (F1 53–77, R≥32 68–93) | 89.7 / 49.7 / **64.0** · R≥32px 86.6 (F1 51–80, R≥32 76–97) | 95.7 / 62.6 / **75.7** · R≥32px 81.7 (F1 74–78, R≥32 79–84) |

Automatic (labels only) for comparison, F1: YOLO11s 78.2; YOLO26s 79.0; YOLO26m 81.1; RF-DETR Small 512 82.8; RF-DETR Small 640 83.6; RF-DETR Small 768 84.5
