# Use-case test results

30 Dec 2026 12:51 · YOLO11s (COCO) + ByteTrack · stops at the first alert

| Use case | Case | Clip | fps | Expected first alert | Got | Result | Message |
|---|---|---|---|---|---|---|---|
| FE-OP-01 | Dock worker walks into yard zone | Restricted-Area-Dock_Worker.mp4 | 3 | 7.3–10.0 s | 8.33 s | pass | Person in Yard east |
| FE-OP-01 | Dock worker walks into yard zone | Restricted-Area-Dock_Worker.mp4 | 5 | 7.3–10.0 s | 8.62 s | pass | Person in Yard east |
| FE-OP-01 | Dock worker never reaches far zone | Restricted-Area-Dock_Worker.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Dock worker never reaches far zone | Restricted-Area-Dock_Worker.mp4 | 5 | none | — | pass |  |
| FE-OP-01 | Five workers walk into front zone at dusk | Dusk-Five-workers.mp4 | 3 | 5.0–10.0 s | 6.0 s | pass | Person in Front |
| FE-OP-01 | Five workers walk into front zone at dusk | Dusk-Five-workers.mp4 | 5 | 5.0–10.0 s | 6.21 s | pass | Person in Front |
| FE-OP-01 | Truck enters road zone at night (vehicles) | NIght-trucks-NoPeople.mp4 | 3 | 4.6–7.6 s | 5.67 s | pass | Truck in Road west |
| FE-OP-01 | Truck enters road zone at night (vehicles) | NIght-trucks-NoPeople.mp4 | 5 | 4.6–7.6 s | 5.62 s | pass | Truck in Road west |
| FE-OP-01 | Empty yard, day | Day-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Empty yard, day | Day-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-01 | Empty yard, night | Night-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Empty yard, night | Night-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-01 | Empty yard, fog | Fog-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Empty yard, fog | Fog-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-01 | Empty yard, dusk | Dusk-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Empty yard, dusk | Dusk-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-01 | Empty yard, rain at night | RainNight-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Empty yard, rain at night | RainNight-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-01 | Empty yard, sunrise | Sunrise-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-01 | Empty yard, sunrise | Sunrise-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-09 | Reach stacker passes workers on walkway | Vehicle person proximity.mp4 | 3 | 3.0–8.0 s | 6.0 s | pass | Person about 1.3 m from a moving truck |
| FE-OP-09 | Reach stacker passes workers on walkway | Vehicle person proximity.mp4 | 5 | 3.0–8.0 s | 5.83 s | pass | Person about 1.4 m from a moving truck |
| FE-OP-09 | Forklifts near workers | Near miss.mp4 | 3 | 0.0–8.0 s | 1.33 s | pass | Person about 1.1 m from a moving truck |
| FE-OP-09 | Forklifts near workers | Near miss.mp4 | 5 | 0.0–8.0 s | 0.83 s | pass | Person about 1.5 m from a moving truck |
| FE-OP-09 | Forklift and utility truck among workers | Dock area.mp4 | 3 | 2.5–20.0 s | 3.33 s | pass | Person about 2.7 m from a moving truck |
| FE-OP-09 | Forklift and utility truck among workers | Dock area.mp4 | 5 | 2.5–20.0 s | 1.62 s | WRONG TIME | Person about 2.1 m from a moving truck |
| FE-OP-09 | Worker, no vehicles | Restricted-Area-Dock_Worker.mp4 | 3 | none | — | pass |  |
| FE-OP-09 | Worker, no vehicles | Restricted-Area-Dock_Worker.mp4 | 5 | none | — | pass |  |
| FE-OP-09 | Workers walk past parked trucks | Dusk-Five-workers.mp4 | 3 | none | — | pass |  |
| FE-OP-09 | Workers walk past parked trucks | Dusk-Five-workers.mp4 | 5 | none | — | pass |  |
| FE-OP-09 | Trucks, no people | NIght-trucks-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-09 | Trucks, no people | NIght-trucks-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-09 | Empty yard, day | Day-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-09 | Empty yard, day | Day-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-10 | Night truck, limit 5 km/h | NIght-trucks-NoPeople.mp4 | 3 | 3.5–7.2 s | 4.67 s | pass | Truck at 29 km/h in Road (limit 5) |
| FE-OP-10 | Night truck, limit 5 km/h | NIght-trucks-NoPeople.mp4 | 5 | 3.5–7.2 s | 4.42 s | pass | Truck at 37 km/h in Road (limit 5) |
| FE-OP-10 | Night truck, limit 80 km/h | NIght-trucks-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-10 | Night truck, limit 80 km/h | NIght-trucks-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-10 | Reach stacker, limit 3 km/h | Vehicle person proximity.mp4 | 3 | 4.0–9.9 s | 7.0 s | pass | Truck at 13 km/h in Right roadway (limit 3) |
| FE-OP-10 | Reach stacker, limit 3 km/h | Vehicle person proximity.mp4 | 5 | 4.0–9.9 s | 7.21 s | pass | Truck at 14 km/h in Right roadway (limit 3) |
| FE-OP-10 | Reach stacker, limit 40 km/h | Vehicle person proximity.mp4 | 3 | none | — | pass |  |
| FE-OP-10 | Reach stacker, limit 40 km/h | Vehicle person proximity.mp4 | 5 | none | — | pass |  |
| FE-OP-10 | Parked cars, limit 5 km/h | download (2).mp4 | 3 | none | — | pass |  |
| FE-OP-10 | Parked cars, limit 5 km/h | download (2).mp4 | 5 | none | — | pass |  |
| FE-OP-11 | Night truck, right way | NIght-trucks-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-11 | Night truck, right way | NIght-trucks-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-11 | Night truck, lane set the other way | NIght-trucks-NoPeople.mp4 | 3 | 3.5–7.2 s | 4.0 s | pass | Truck going the wrong way in Road (8 m) |
| FE-OP-11 | Night truck, lane set the other way | NIght-trucks-NoPeople.mp4 | 5 | 3.5–7.2 s | 3.62 s | pass | Truck going the wrong way in Road (6 m) |
| FE-OP-11 | Reach stacker drives away, lane set towards camera | Vehicle person proximity.mp4 | 3 | 4.0–9.9 s | 7.33 s | pass | Truck going the wrong way in Right roadway (6 m) |
| FE-OP-11 | Reach stacker drives away, lane set towards camera | Vehicle person proximity.mp4 | 5 | 4.0–9.9 s | 7.0 s | pass | Truck going the wrong way in Right roadway (5 m) |
| FE-OP-11 | Reach stacker drives away, lane set away | Vehicle person proximity.mp4 | 3 | none | — | pass |  |
| FE-OP-11 | Reach stacker drives away, lane set away | Vehicle person proximity.mp4 | 5 | none | — | pass |  |
| FE-OP-11 | Parked cars | download (2).mp4 | 3 | none | — | pass |  |
| FE-OP-11 | Parked cars | download (2).mp4 | 5 | none | — | pass |  |
| FE-OP-14 | Parked rows in a no-parking zone, 5 s | archive/test-site-2026-12-28/clips/gemini_generated_video_44d6bf47.mp4 | 3 | 4.5–6.5 s | 5.0 s | pass | Car stopped in No parking for 5 s |
| FE-OP-14 | Parked rows in a no-parking zone, 5 s | archive/test-site-2026-12-28/clips/gemini_generated_video_44d6bf47.mp4 | 5 | 4.5–6.5 s | 5.21 s | pass | Car stopped in No parking for 5 s |
| FE-OP-14 | Aisle with a moving and a spinning car, 3 s | archive/test-site-2026-12-28/clips/gemini_generated_video_44d6bf47.mp4 | 3 | none | — | pass |  |
| FE-OP-14 | Aisle with a moving and a spinning car, 3 s | archive/test-site-2026-12-28/clips/gemini_generated_video_44d6bf47.mp4 | 5 | none | — | pass |  |
| FE-OP-14 | Moving traffic on a road, 3 s | archive/test-site-2026-12-28/clips/gemini_generated_video_d8900dc0.mp4 | 3 | none | — | pass |  |
| FE-OP-14 | Moving traffic on a road, 3 s | archive/test-site-2026-12-28/clips/gemini_generated_video_d8900dc0.mp4 | 5 | none | — | pass |  |
| FE-OP-14 | Parked lorries beside walkway, 5 s | Dusk-Five-workers.mp4 | 3 | 4.5–6.5 s | 5.0 s | pass | Truck stopped in Lorry bay for 5 s |
| FE-OP-14 | Parked lorries beside walkway, 5 s | Dusk-Five-workers.mp4 | 5 | 4.5–6.5 s | 5.21 s | pass | Truck stopped in Lorry bay for 5 s |
| FE-OP-14 | Ferry car park, parked cars, 5 s | download (2).mp4 | 3 | 4.5–6.5 s | 5.0 s | pass | Car stopped in Car park for 5 s |
| FE-OP-14 | Ferry car park, parked cars, 5 s | download (2).mp4 | 5 | 4.5–6.5 s | 5.0 s | pass | Car stopped in Car park for 5 s |
| FE-OP-14 | Reach stacker driving on quay, 3 s | Vehicle person proximity.mp4 | 3 | none | — | pass |  |
| FE-OP-14 | Reach stacker driving on quay, 3 s | Vehicle person proximity.mp4 | 5 | none | — | pass |  |
| FE-OP-14 | Night truck driving past, 3 s | NIght-trucks-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-14 | Night truck driving past, 3 s | NIght-trucks-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-OP-14 | Empty yard, 3 s | Day-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-OP-14 | Empty yard, 3 s | Day-NoPeople.mp4 | 5 | none | — | pass |  |
| FE-PS-18 | Two people walk across the bays, off the walkway | gemini_generated_video_c33d4b81.mp4 | 3 | 3.0–5.0 s | 4.0 s | pass | Person walking outside the walkways |
| FE-PS-18 | Two people walk across the bays, off the walkway | gemini_generated_video_c33d4b81.mp4 | 5 | 3.0–5.0 s | 3.42 s | pass | Person walking outside the walkways |
| FE-OP-03 | Worker beside the hanging pallet while the forklift lifts | gemini_generated_video_3ad5f25a.mp4 | 3 | 0.2–1.0 s | 0.67 s | pass | Person in lift zone Pallet lift while equipment works there |
| FE-OP-03 | Worker beside the hanging pallet while the forklift lifts | gemini_generated_video_3ad5f25a.mp4 | 5 | 0.2–1.0 s | 0.62 s | pass | Person in lift zone Pallet lift while equipment works there |
| FE-SC-01 | Dusk workers cross the gate line walking in | Dusk-Five-workers.mp4 | 3 | 4.0–5.5 s | 4.33 s | pass | Person crossed Gate line (A→B) |
| FE-SC-01 | Dusk workers cross the gate line walking in | Dusk-Five-workers.mp4 | 5 | 4.0–5.5 s | 4.0 s | pass | Person crossed Gate line (A→B) |
| FE-SC-01 | Dusk workers walk in; only walking out alerts | Dusk-Five-workers.mp4 | 3 | none | — | pass |  |
| FE-SC-01 | Dusk workers walk in; only walking out alerts | Dusk-Five-workers.mp4 | 5 | none | — | pass |  |
| FE-OP-11 | Car and loader drive against the set direction (lane set the other way) | archive/test-site-2026-12-28/clips/gemini_generated_video_d8900dc0.mp4 | 3 | 4.5–6.5 s | 6.0 s | pass | Car going the wrong way in Near lanes (7 m) |
| FE-OP-11 | Car and loader drive against the set direction (lane set the other way) | archive/test-site-2026-12-28/clips/gemini_generated_video_d8900dc0.mp4 | 5 | 4.5–6.5 s | 5.62 s | pass | Car going the wrong way in Near lanes (6 m) |
| FE-OP-11 | Car and loader drive the allowed way | archive/test-site-2026-12-28/clips/gemini_generated_video_d8900dc0.mp4 | 3 | none | — | pass |  |
| FE-OP-11 | Car and loader drive the allowed way | archive/test-site-2026-12-28/clips/gemini_generated_video_d8900dc0.mp4 | 5 | none | 4.42 s | FALSE ALERT | Car going the wrong way in Near lanes (7 m) |
| FE-PS-10 | Person sitting in the rain using a phone | gemini_generated_video_01f5eab0.mp4 | 3 | 1.0–2.5 s | 1.67 s | pass | Person using a phone (phone 0.57) |
| FE-PS-10 | Person sitting in the rain using a phone | gemini_generated_video_01f5eab0.mp4 | 5 | 1.0–2.5 s | 2.0 s | pass | Person using a phone (phone 0.56) |
| FE-PS-10 | Dock workers, no phones | Dock area.mp4 | 3 | none | — | pass |  |
| FE-PS-10 | Dock workers, no phones | Dock area.mp4 | 5 | none | — | pass |  |
| FE-OP-27 | Walker enters the margin round the DG stack | gemini_generated_video_c33d4b81.mp4 | 3 | 7.0–8.5 s | 8.0 s | pass | Person in dangerous-goods zone DG stack + margin |
| FE-OP-27 | Walker enters the margin round the DG stack | gemini_generated_video_c33d4b81.mp4 | 5 | 7.0–8.5 s | 8.21 s | pass | Person in dangerous-goods zone DG stack + margin |
| FE-OP-46 | Car drives through the exit stop line without stopping | archive/test-site-2026-12-28/clips/gemini_generated_video_44d6bf47.mp4 | 3 | 4.2–5.2 s | 4.67 s | pass | Car crossed Stop line without stopping (still 0.3 s of 1 s) |
| FE-OP-46 | Car drives through the exit stop line without stopping | archive/test-site-2026-12-28/clips/gemini_generated_video_44d6bf47.mp4 | 5 | 4.2–5.2 s | 4.62 s | pass | Car crossed Stop line without stopping (still 0.4 s of 1 s) |
| FE-PS-01 | Helmetless worker and suited visitor | gemini_generated_video_3ad5f25a.mp4 | 3 | 2.0–3.2 s | 2.33 s | pass | Person without helmet |
| FE-PS-01 | Helmetless worker and suited visitor | gemini_generated_video_3ad5f25a.mp4 | 5 | 2.0–3.2 s | 2.83 s | pass | Person without vest |
| FE-PS-01 | Dusk workers in beanies and a hood | Dusk-Five-workers.mp4 | 3 | 1.5–5.0 s | 4.33 s | pass | Person without helmet |
| FE-PS-01 | Dusk workers in beanies and a hood | Dusk-Five-workers.mp4 | 5 | 1.5–5.0 s | 3.83 s | pass | Person without helmet |
| FE-PS-01 | Dock workers all in helmets and vests | Dock area.mp4 | 3 | none | — | pass |  |
| FE-PS-01 | Dock workers all in helmets and vests | Dock area.mp4 | 5 | none | — | pass |  |
| FE-PV-01 | Fire on the quay at night | Fire alert.mp4 | 3 | 1.0–2.0 s | 1.33 s | pass | Fire detected |
| FE-PV-01 | Fire on the quay at night | Fire alert.mp4 | 5 | 1.0–2.0 s | 1.4 s | pass | Fire detected |
| FE-PV-01 | Night quay, no fire | Night-NoPeople.mp4 | 3 | none | — | pass |  |
| FE-PV-01 | Night quay, no fire | Night-NoPeople.mp4 | 5 | none | — | pass |  |

**FE-OP-01 at 3 fps: 10/10 pass**

**FE-OP-01 at 5 fps: 10/10 pass**

**FE-OP-03 at 3 fps: 1/1 pass**

**FE-OP-03 at 5 fps: 1/1 pass**

**FE-OP-09 at 3 fps: 7/7 pass**

**FE-OP-09 at 5 fps: 6/7 pass**

**FE-OP-10 at 3 fps: 5/5 pass**

**FE-OP-10 at 5 fps: 5/5 pass**

**FE-OP-11 at 3 fps: 7/7 pass**

**FE-OP-11 at 5 fps: 6/7 pass**

**FE-OP-14 at 3 fps: 8/8 pass**

**FE-OP-14 at 5 fps: 8/8 pass**

**FE-OP-27 at 3 fps: 1/1 pass**

**FE-OP-27 at 5 fps: 1/1 pass**

**FE-OP-46 at 3 fps: 1/1 pass**

**FE-OP-46 at 5 fps: 1/1 pass**

**FE-PS-01 at 3 fps: 3/3 pass**

**FE-PS-01 at 5 fps: 3/3 pass**

**FE-PS-10 at 3 fps: 2/2 pass**

**FE-PS-10 at 5 fps: 2/2 pass**

**FE-PS-18 at 3 fps: 1/1 pass**

**FE-PS-18 at 5 fps: 1/1 pass**

**FE-PV-01 at 3 fps: 2/2 pass**

**FE-PV-01 at 5 fps: 2/2 pass**

**FE-SC-01 at 3 fps: 2/2 pass**

**FE-SC-01 at 5 fps: 2/2 pass**
