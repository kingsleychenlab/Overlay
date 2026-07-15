"""YOLOv8 detector for door/window symbols.

Loads a fine-tuned checkpoint and emits door/window nodes. ``ultralytics`` and
``torch`` are heavy optional deps, so they are imported lazily inside
``detect`` -- importing this module (and the rest of the pipeline) never
requires them, only actually running the learned detector does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

from overlay.graph import BBox, ElementGraph, Node

DEFAULT_WEIGHTS = Path(__file__).resolve().parents[2] / "models" / "openings_yolov8n.pt"


@dataclass
class YoloOpeningDetector:
    """Detect doors/windows with a fine-tuned YOLOv8 model."""

    weights: Path = DEFAULT_WEIGHTS
    conf: float = 0.25
    iou: float = 0.5
    device: Optional[str] = None
    classes: list[str] = field(default_factory=lambda: ["door", "window"])
    name: str = "yolov8n-openings"

    def __post_init__(self) -> None:
        self.weights = Path(self.weights)
        self._model = None  # lazy

    @property
    def produces(self) -> tuple[str, ...]:
        return tuple(self.classes)

    def available(self) -> bool:
        return self.weights.exists()

    def _load(self):
        if self._model is None:
            if not self.weights.exists():
                raise FileNotFoundError(
                    f"YOLO weights not found at {self.weights}. Train first: "
                    "python scripts/train_yolo.py"
                )
            from ultralytics import YOLO

            self._model = YOLO(str(self.weights))
        return self._model

    def detect(self, image: np.ndarray) -> ElementGraph:
        model = self._load()
        result = model.predict(
            image, conf=self.conf, iou=self.iou, device=self.device, verbose=False
        )[0]

        graph = ElementGraph(
            meta={
                "kind": "detection",
                "detector": self.name,
                "produces": list(self.produces),
                "image_size": [image.shape[1], image.shape[0]],
            }
        )
        counters: dict[str, int] = {}
        for box in result.boxes:
            cls = int(box.cls[0])
            name = self.classes[cls] if cls < len(self.classes) else str(cls)
            x0, y0, x1, y1 = (float(v) for v in box.xyxy[0])
            score = float(box.conf[0])
            idx = counters.get(name, 0)
            counters[name] = idx + 1
            graph.add_node(
                Node(
                    id=f"{name}_{idx}",
                    type=name,
                    bbox=BBox(x0, y0, x1, y1),
                    polygon=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
                    attributes={
                        "score": round(score, 3),
                        "orientation": "H" if (x1 - x0) >= (y1 - y0) else "V",
                    },
                )
            )
        return graph
