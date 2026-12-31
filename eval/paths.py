"""Paths stored in the eval files are relative, so the files carry no one's home folder.

- inside this project:      'eval/data/coco/val2017/000000000139.jpg', 'archive/.../clip.mp4'
- in the outside data sets: '$DATASETS/zone-person/...'  ($DATASETS = SENTINEL_DATASETS, default ~/Documents/port-safety )
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASETS = Path(os.environ.get('SENTINEL_DATASETS', Path.home() / 'Documents' / 'port-safety '))
TOKEN = '$DATASETS/'


def rel(p):
    """Absolute path -> the form stored in the eval files."""
    p = str(p)
    for base, pre in ((str(DATASETS) + '/', TOKEN), (str(ROOT) + '/', '')):
        if p.startswith(base):
            return pre + p[len(base):]
    return p


def resolve(p):
    """Stored form -> absolute path on this machine."""
    p = str(p)
    if p.startswith(TOKEN):
        return DATASETS / p[len(TOKEN):]
    q = Path(p).expanduser()
    return q if q.is_absolute() else ROOT / q
