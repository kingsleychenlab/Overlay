"""Detect-and-diff service used by the API.

Wraps the whole pipeline behind two calls: ``detect(image_bytes)`` and
``diff(before_bytes, after_bytes)``. The detector (classical structure + YOLO
openings) and diff config are built once and reused across requests. The YOLO
model, if present, is loaded lazily on first detection.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from overlay.adapters import FloorplanAdapter
from overlay.adapters.floorplan import TYPE_COLORS_BGR
from overlay.detection import ClassicalFloorplanDetector, FloorplanDetector
from overlay.diff import diff_graphs
from overlay.graph import ElementGraph

DEFAULT_WEIGHTS = Path(__file__).resolve().parents[2] / "models" / "openings_yolov8n.pt"


def _bgr_to_hex(bgr: tuple[int, int, int]) -> str:
    b, g, r = bgr
    return f"#{r:02x}{g:02x}{b:02x}"


@dataclass
class DiffService:
    weights: Path = DEFAULT_WEIGHTS
    use_yolo: bool = True

    def __post_init__(self) -> None:
        openings = None
        if self.use_yolo:
            from overlay.detection.yolo import YoloOpeningDetector

            det = YoloOpeningDetector(weights=self.weights)
            if det.available():
                openings = det
        self.detector = FloorplanDetector(
            structural=ClassicalFloorplanDetector(), openings=openings
        )
        self.adapter = FloorplanAdapter()
        self.diff_cfg = self.adapter.diff_config()

    # -- capabilities ------------------------------------------------------

    @property
    def has_yolo(self) -> bool:
        return self.detector.openings is not None

    def config(self) -> dict:
        return {
            "element_types": self.adapter.element_types,
            "colors": {t: _bgr_to_hex(c) for t, c in TYPE_COLORS_BGR.items()},
            "change_colors": {"added": "#00c800", "removed": "#ff0000", "modified": "#ffd700"},
            "detector": self.detector.name,
            "openings_model": self.detector.openings.name if self.has_yolo else None,
        }

    # -- core --------------------------------------------------------------

    def _decode(self, data: bytes) -> np.ndarray:
        arr = np.frombuffer(data, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Could not decode image (unsupported or corrupt format).")
        return img

    def detect(self, data: bytes) -> tuple[np.ndarray, ElementGraph]:
        img = self._decode(data)
        graph = self.detector.detect(img)
        self.adapter.build_edges(graph)
        return img, graph

    def diff(self, before_bytes: bytes, after_bytes: bytes) -> dict:
        img_a, graph_a = self.detect(before_bytes)
        img_b, graph_b = self.detect(after_bytes)
        result = diff_graphs(graph_a, graph_b, self.diff_cfg)

        return {
            "before": {
                "graph": graph_a.to_dict(),
                "image_size": [img_a.shape[1], img_a.shape[0]],
            },
            "after": {
                "graph": graph_b.to_dict(),
                "image_size": [img_b.shape[1], img_b.shape[0]],
            },
            "changes": [c.to_dict() for c in result.changes],
            "counts": result.counts(),
        }
