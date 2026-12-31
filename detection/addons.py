"""Add-on models (fire, PPE) that run on the same image as the main detector, without tracking.

Their objects get negative ids that are only unique within one frame (rules must not follow them over time).
A rule lists the add-ons it needs in META['models']. The current add-on weights are Ultralytics YOLOv8 models
(AGPL-3.0), so Ultralytics is imported only when an add-on is loaded.
"""
from __future__ import annotations
from pathlib import Path
from .hivis import check_vests

HERE = Path(__file__).resolve().parent

# add-on model name -> weights file in models/ and its class index (or class name) -> reported name
ADDONS = {
    # D-Fire dataset, YOLOv8n (copied from the port-safety fire work)
    'fire': ('dfire-yolov8n.pt', {0: 'smoke', 1: 'fire'}),
    # helmet / vest model. Any YOLO model whose class names include these works; the names are matched
    # case-insensitively with '-', '_' and ' ' treated alike.
    'ppe': ('ppe.pt', {'helmet': 'helmet', 'hardhat': 'helmet', 'hard hat': 'helmet', 'no helmet': 'no helmet',
                       'no hardhat': 'no helmet', 'head': 'no helmet', 'vest': 'vest', 'safety vest': 'vest',
                       'no vest': 'no vest', 'no safety vest': 'no vest'}),
}


class AddonMissing(RuntimeError):
    pass


def _norm(name):
    return str(name).lower().replace('-', ' ').replace('_', ' ').strip()


class Addons:
    """The add-on models one detector runs. `run` appends their objects to the frame's object list."""

    def __init__(self, names, device: str, imgsz: int = 960, conf: float = 0.25, hivis_check: bool = True):
        self.device, self.imgsz, self.conf = device, imgsz, conf
        self.hivis_check = hivis_check                    # PPE: a "vest" without hi-vis colour becomes "no vest"
        self.models = []                                  # [(name, model, {class index: name})]
        for name in names:
            if name not in ADDONS:
                raise AddonMissing(f'unknown add-on model {name!r}; known: {", ".join(ADDONS)}')
            file, names_map = ADDONS[name]
            path = HERE / 'models' / file
            if not path.exists():
                raise AddonMissing(f'the {name} model is not installed: put its weights at detection/models/{file}')
            from ultralytics import YOLO
            m = YOLO(str(path))
            if isinstance(next(iter(names_map)), int):
                keep = names_map
            else:                                         # match by class name
                keep = {i: names_map[_norm(n)] for i, n in m.names.items() if _norm(n) in names_map}
            if not keep:
                raise AddonMissing(f'the {name} model at detection/models/{file} has none of the classes '
                                   f'{sorted(set(names_map.values()))}')
            self.models.append((name, m, keep))

    def run(self, image, objects: list) -> None:
        for name, m, keep in self.models:
            a = m.predict(image, imgsz=self.imgsz, conf=self.conf, classes=list(keep), device=self.device,
                          verbose=False)[0]
            if a.boxes is None:
                continue
            found = [{'id': -(len(objects) + j + 1), 'cls': keep[int(k)], 'box': [round(v, 1) for v in box],
                      'conf': round(float(c), 3)}
                     for j, (box, c, k) in enumerate(zip(a.boxes.xyxy.tolist(), a.boxes.conf.tolist(), a.boxes.cls.tolist()))]
            if name == 'ppe' and self.hivis_check:
                check_vests(image, found)
            objects.extend(found)
