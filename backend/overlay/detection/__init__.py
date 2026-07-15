"""Detection: raster image -> typed element graph. Pluggable per domain."""

from overlay.detection.base import Detector
from overlay.detection.classical import ClassicalFloorplanDetector
from overlay.detection.floorplan import FloorplanDetector

__all__ = ["Detector", "ClassicalFloorplanDetector", "FloorplanDetector"]

# YoloOpeningDetector is imported lazily by callers (heavy torch/ultralytics dep).
