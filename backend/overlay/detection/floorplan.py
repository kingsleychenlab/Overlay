"""Fusion detector: classical structure + learned openings -> one graph.

This is the production detector the API/demo uses. It runs the classical
detector for walls and rooms and, when a YOLO model is available, the learned
detector for doors/windows, then merges both into a single
:class:`ElementGraph`. Either source is optional, so the pipeline degrades
gracefully (structure-only if no model is trained yet).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from overlay.detection.classical import ClassicalFloorplanDetector
from overlay.graph import ElementGraph


@dataclass
class FloorplanDetector:
    structural: ClassicalFloorplanDetector = field(default_factory=ClassicalFloorplanDetector)
    openings: Optional[object] = None  # YoloOpeningDetector or any Detector
    name: str = "floorplan-fusion-v1"

    def detect(self, image: np.ndarray) -> ElementGraph:
        graph = self.structural.detect(image)
        produces = set(graph.meta.get("produces", []))

        if self.openings is not None:
            opening_graph = self.openings.detect(image)
            for node in opening_graph.nodes:
                graph.add_node(node)  # ids are type-prefixed -> no collisions
            produces |= set(opening_graph.meta.get("produces", []))
            graph.meta["openings_detector"] = getattr(self.openings, "name", "unknown")

        graph.meta["detector"] = self.name
        graph.meta["produces"] = sorted(produces)
        graph.meta["image_size"] = [image.shape[1], image.shape[0]]
        return graph
