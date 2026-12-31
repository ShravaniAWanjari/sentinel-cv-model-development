"""Command line: write one JSON frame per line.

    python -m detection.run_detection clip.mp4 --fps 5 > frames.jsonl
"""
import argparse, json, sys
from . import Detector
from .video import frames

ap = argparse.ArgumentParser()
ap.add_argument('video')
ap.add_argument('--fps', type=float, default=5)
ap.add_argument('--imgsz', type=int, default=960)
ap.add_argument('--conf', type=float, default=0.25)
a = ap.parse_args()
det = Detector(imgsz=a.imgsz, conf=a.conf)
for t, image in frames(a.video, a.fps):
    sys.stdout.write(json.dumps(det.detect(image, t)) + '\n')
