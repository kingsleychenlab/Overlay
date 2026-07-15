"""Detector interface.

A detector turns a raster image into an :class:`ElementGraph`. Keeping this a
minimal ``Protocol`` (rather than a heavy base class) is what makes the model
swappable: a classical-CV detector, a fine-tuned YOLOv8 detector, or a hybrid
all satisfy the same contract, and the rest of the pipeline is indifferent to
which one produced the graph.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from overlay.graph import ElementGraph


@runtime_checkable
class Detector(Protocol):
    #: Human-readable identifier recorded in graph.meta["detector"].
    name: str

    def detect(self, image: np.ndarray) -> ElementGraph:
        """Detect elements in a BGR image and return a typed graph."""
        ...
