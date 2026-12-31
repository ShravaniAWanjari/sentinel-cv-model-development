"""Sentinel detection: video in, tracked objects out (JSON). Knows nothing about rules or use cases.

    from detection import Detector, frames
    det = Detector()                      # RF-DETR Small + Apache ByteTrack (YoloDetector for the YOLO one)
    for t, image in frames('clip.mp4', fps=5):
        frame = det.detect(image, t)      # {'t', 'width', 'height', 'objects': [...]}
"""
from .rfdetr_detector import RFDetrDetector
from .detector import YoloDetector, CLASSES
from .video import frames, info, frame_at

Detector = RFDetrDetector                 # the default since 30 Dec 2026

__all__ = ['Detector', 'RFDetrDetector', 'YoloDetector', 'CLASSES', 'frames', 'info', 'frame_at']
