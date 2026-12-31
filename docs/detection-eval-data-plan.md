# Plan: data for detection evals, made with VisIntel Distil

30 Dec 2026. Source tool: [deva-ghb/vision-intelligence-distil](https://github.com/deva-ghb/vision-intelligence-distil)
(commit 57ae8a1, 18 Dec 2026), read but not run.

## Why

Today `eval/cases.json` tests the **rules** on whole clips: does the first alert land in the right second? It cannot
say why a rule missed. Was the person never detected, was the forklift called a truck too weakly, or did the track
id switch? Swapping YOLO11s, YOLO26s or RF-DETR shows up only as pass/fail counts.

A detection eval set answers the layer below: for each model, how many people, vehicles, phones, helmets and fires it
finds, how many it invents, and how often a track changes number. Rule results and detection results together point
at the part to fix.

## What the tool does, in short

| Step | What it does | File |
|---|---|---|
| Plan | A written brief becomes classes (with a "what counts / where the edges go" description each), scenes, sequences, conditions and photo searches. A person edits the plan before anything costs money. | `studio/planner.py` |
| Pictures | Openly licensed photos (Wikimedia Commons, Openverse; CC0, public domain, CC BY only, no share-alike) checked by Gemini for fit. AI-made pictures and 1-second-step sequences from Gemini image models. Our own photos and **videos** (evenly spaced frames, one sequence per clip). | `studio/sources.py` |
| Labels | GPT-6.1 Terra and Gemini 3.1 Flash-Lite each draw boxes without seeing the other's. Gemini 3.8 Flash settles disagreements. Large disputed boxes are marked "Needs a look" for a person. Sequences get one number per physical thing (tracks). | `studio/labels.py` |
| Review | Web app: keep, fix or reject each picture. | `studio/server.py` |
| Splits | Whole sequences and near-duplicates stay together; real photos go to val/test first. | `studio/splits.py` |
| Augment | Free changed copies (night, rain, fog, blur, compression, low resolution and more), from training pictures only. | `studio/augment.py` |
| Export | Zip: `data.yaml`, `images/` and `labels/` (YOLO), `tracks/<seq>/gt.txt` (MOTChallenge), `manifest.csv`, `ATTRIBUTION.csv`. | `studio/export.py` |

The repo measured its labels against people's: the vote scores 0.905. Boxes both labellers drew were right 98% of
the time, boxes only one drew 41%. Boxes are looser than people's (mAP50-95 drops more than mAP50). Tracks,
action classes and Sentinel footage have not been measured.

## What changes when the data is for testing, not training

1. **Every eval label is checked by a person.** For training, 0.905 is good enough. For an eval it is not: a
   ground truth that is 10% wrong cannot measure a model to better than 10%, and loose boxes punish good models on
   mAP50-95. The vote is the pre-label; a person keeps, fixes or rejects every picture, not just the "Needs a look"
   ones. Disputed boxes (one vote) are where to look first.
2. **Everything goes to the test split.** No training or validation split and no augmented copies in the main
   score. The tool's split step is skipped: we export the zip and treat every picture as test.
3. **Real pictures are the score; AI pictures are a separate slice.** The repo itself says a score on made-up
   pictures says little about real cameras. AI-made pictures are kept only for scenes that are rare or unsafe to film
   (fire, phone in hand, bare heads, person under a load), and reported apart.
4. **Classes match what the models output.** Boxes are drawn for the classes our detectors report (below), with the
   same names, so no mapping is guessed later. Forklifts and reach stackers get their own class: COCO models call them
   "truck" (weakly; see the 30 Dec YOLO26s lift-zone miss), and the eval scores them both as "truck" and on their own.
5. **Robustness slices are made from eval pictures on purpose.** The tool only augments training pictures. For eval
   we want the same night, rain, compression and low-resolution changes applied to the real test pictures as a marked
   "stress" slice, scored apart from the clean pictures. Done in Sentinel with the same Albumentations operations
   (MIT), not in the tool.

## Classes

| Class | Kind | Used by | Box rule (goes in the plan's description) |
|---|---|---|---|
| person | object | 9 of the 13 rules | whole visible body, include partly hidden people, leave out reflections and posters |
| car | object | speeding, wrong way, stop line, parking, proximity | whole vehicle body including mirrors |
| truck | object | same + lift zone | lorries, tractor units, trailers attached |
| forklift | object | lift zone, proximity | the machine including mast and forks; scored also as "truck" |
| reach_stacker | object | lift zone, proximity | the machine including boom; scored also as "truck" |
| bus, motorcycle, bicycle | object | vehicle rules | whole vehicle; a rider is a separate person box |
| cell_phone | object | phone use | the phone only, in hand or at the ear |
| helmet, no_helmet | state | PPE | the head; "no_helmet" only when the head is clearly visible and bare (beanie or hood counts as no helmet) |
| vest, no_vest | state | PPE | the torso; "vest" only for hi-vis (yellow, orange, lime with stripes); a suit or a plain jacket is "no_vest" |
| fire, smoke | object | fire and smoke | visible flame; thick smoke plume (not steam or dust) |

## Datasets to build (eval set v1)

Each is one dataset in the tool, so plans, costs and reviews stay separate.

| Set | Source | Pictures | Why |
|---|---|---|---|
| **E1 Port clips** | Our clips in ~/Downloads via upload: real footage first (Dock area, Dusk-Five-workers, Restricted-Area-Dock_Worker, Vehicle person proximity, NIght-trucks-NoPeople, the weather "NoPeople" clips, No-Vest-Night-OnePerson, Fog-OnePerson-carryingpole, OnePerson-ClimbingLadder, Near miss, Warehouse 7, the 4 numbered stock clips). 1 frame every 2 s, up to 10 a clip. | ~250 | the score that matters: our camera angles, distances, weather |
| **E2 Tracking sequences** | 6 of the same clips at 5 frames a second for 10 s (50 frames each), labelled as sequences | ~300 | track id switches (`gt.txt`), which break dwell, speed and stop-line rules |
| **E3 Open photos** | Wikimedia / Openverse searches the planner writes: "container terminal", "forklift", "reach stacker", "hard hat worker", "dock worker", "truck yard", "port fire" and more | ~300 | more people, vehicles and PPE than our clips hold |
| **E4 Rare scenes (AI-made)** | Planner scenes for fire, smoke, phone in hand, bare heads, suits on the quay, person under a hanging load, night and rain; about one in seven a look-alike with nothing wrong | ~150 + 4 sequences | classes our footage barely has; scored apart |
| **E5 Stress copies** | E1 and E3 with night, rain, fog, compression and low resolution, made in Sentinel | ~550 (copies) | how fast each model degrades |

Aim for at least 150 boxes of every class across E1 and E3 so per-class scores are stable. Fill gaps from E4
(cell phone, fire and no_helmet are the likely ones). The tool's gap report (`export.gaps`) shows the counts.

Rules for sources (as for training data): only CC0, public domain or CC BY photos (the tool already filters).
No Kaggle CC BY-ND, no share-alike. Ferry, stock and MOT clips stay test only. `ATTRIBUTION.csv` travels with the set.
People in web photos have privacy rights the licence does not cover, so the set stays internal.

The 14 `gemini_generated_video_*` clips are AI-made video. Frames from them go in E4 (synthetic), not E1.

## Cost and time

From the repo's measurements (18 Dec 2026 prices): about 1 cent per labelled picture and 4 cents per AI-made
picture. Google allowed about 2–3 AI pictures a minute.

| Set | Labelling | Making | Total |
|---|---|---|---|
| E1 + E2 (~550 frames) | ~$5.50 | — | ~$6 |
| E3 (~300 photos, plus Gemini fit checks) | ~$3 | ~$1 | ~$4 |
| E4 (~150 pictures + 4 × 6 frames) | ~$1.75 | ~$7 | ~$9 |
| E5 | free | free | — |
| **All** | | | **≈ $20**, with a spending limit of $30 set in the tool |

The real cost is the review: 1,000 pictures at about 20 seconds each is roughly 5–6 hours of a person's time.
Doing E1 first (about 1.5 hours) gives a usable eval quickly.

## How Sentinel uses the zips

1. `eval/detect_sets/<set>/` holds each unpacked zip (not committed if it carries web photos; the manifest and
   labels are small enough to keep).
2. A new `eval/detect_eval.py` runs any detector (`Detector`, `Detector(weights=yolo11s)`, `RFDetrDetector('small')`)
   over a set and writes `eval/detect_results.md`:
   - per class: precision and recall at the confidence each rule uses (0.25, 0.35, 0.4), AP50 and AP50-95
     (supervision's `MeanAveragePrecision`, MIT, already installed);
   - by size: small (under 32 px tall), medium, large, since distant people are the common miss;
   - by slice: real (E1, E3), AI-made (E4), stress (E5, each change separately);
   - tracking on E2: IDF1, ID switches and fragmented tracks from `gt.txt` (`motmetrics`, MIT);
   - speed per frame, from the same run.
3. The rule eval (`eval/run_cases.py`) stays as it is; both reports are read together when choosing a model.

## Steps

1. Run the tool locally (`./run.sh`, port 8800, not 8830 or 5175). You enter the Azure OpenAI and Gemini keys on its
   Connections page; I never type them.
2. Make E1: upload the clips, write the brief from the class table above, check the plan, build, then review every
   picture.
3. Write `eval/detect_eval.py` and score YOLO11s, YOLO26s and RF-DETR Small/Medium on E1.
4. Make E2 and E3, add tracking metrics, then E4 and E5.
5. When reviewing, also record how often the vote was wrong on our footage. That is the first measurement of the
   tool on Sentinel cameras, which the repo lists as unmeasured.

## Points to settle

- **Who owns the tool's code.** It lives in a separate repo. Sentinel only reads the zips it exports; no code is
  copied across, so the two stay separate.
- **Review by one person or two.** For the final numbers, a second person checking a 10% sample tells us how
  consistent the human labels are.
- **Training later.** The same tool can make training sets for the custom models. Those must never reuse eval
  pictures: E1–E4 picture fingerprints (`sources.fingerprint`) go on a "never train" list.
