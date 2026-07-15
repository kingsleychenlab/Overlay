"""Visual validation: draw an ElementGraph back onto its raster.

Used at every checkpoint to eyeball whether detection/annotation lines up with
pixels. Colors come from the domain adapter so detected and ground-truth graphs
render consistently.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from overlay.adapters import FloorplanAdapter
from overlay.graph import ElementGraph, Node


def draw_graph(
    image: np.ndarray,
    graph: ElementGraph,
    adapter: Optional[FloorplanAdapter] = None,
    *,
    alpha: float = 0.9,
    draw_labels: bool = True,
    thickness: int = 2,
) -> np.ndarray:
    """Return a copy of ``image`` with the graph's nodes drawn on top."""
    adapter = adapter or FloorplanAdapter()
    canvas = image.copy()
    overlay = image.copy()

    for node in graph.nodes:
        color = adapter.color_for(node.type)
        _draw_node(overlay, node, color, thickness)

    cv2.addWeighted(overlay, alpha, canvas, 1 - alpha, 0, canvas)

    if draw_labels:
        for node in graph.nodes:
            _draw_label(canvas, node, adapter.color_for(node.type))

    return canvas


def _draw_node(img: np.ndarray, node: Node, color, thickness: int) -> None:
    if node.type in ("wall", "railing") and node.polygon and len(node.polygon) == 2:
        # Wall drawn as its center line segment.
        (x1, y1), (x2, y2) = node.polygon
        cv2.line(img, (int(x1), int(y1)), (int(x2), int(y2)), color, thickness)
        return

    if node.type == "room" and node.polygon:
        pts = np.array(node.polygon, dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(img, [pts], isClosed=True, color=color, thickness=thickness)
        return

    if node.polygon and len(node.polygon) >= 3:
        pts = np.array(node.polygon, dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(img, [pts], isClosed=True, color=color, thickness=thickness)
    else:
        b = node.bbox
        cv2.rectangle(
            img, (int(b.x0), int(b.y0)), (int(b.x1), int(b.y1)), color, thickness
        )


def _draw_label(img: np.ndarray, node: Node, color) -> None:
    label = node.attributes.get("label") or node.type
    cx, cy = node.centroid
    cv2.putText(
        img,
        str(label),
        (int(cx) - 10, int(cy)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.4,
        color,
        1,
        cv2.LINE_AA,
    )


def counts_by_type(graph: ElementGraph) -> dict[str, int]:
    out: dict[str, int] = {}
    for n in graph.nodes:
        out[n.type] = out.get(n.type, 0) + 1
    return out
