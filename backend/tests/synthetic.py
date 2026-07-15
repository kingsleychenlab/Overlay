"""Generate a synthetic CubiCasa-format sample (raster + model.svg).

Lets us exercise the parser, detector, and visualizer without the 5 GB
dataset. The SVG mirrors CubiCasa's structure (``<g id="Wall">`` etc. with a
child ``<polygon points="x,y ...">``) and the raster draws matching black wall
strokes on white so the classical detector has real pixels to work on.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

W, H = 480, 360

# Thin filled rectangles (CubiCasa represents walls as polygons).
_WALLS = [
    # top, bottom, left, right (outer), and an interior divider with a doorway gap
    (10, 10, 470, 18),     # top
    (10, 342, 470, 350),   # bottom
    (10, 10, 18, 350),     # left
    (462, 10, 470, 350),   # right
    (236, 18, 244, 150),   # divider (upper part)
    (236, 210, 244, 342),  # divider (lower part) -> gap 150..210 = doorway
]

_ROOMS = [
    ("Bedroom", (18, 18, 236, 342)),
    ("LivingRoom", (244, 18, 462, 342)),
]

_DOOR = (232, 150, 248, 210)
_WINDOW = (120, 10, 180, 18)


def _rect_points(x0: int, y0: int, x1: int, y1: int) -> str:
    # Trailing space matches CubiCasa's format (their parser drops the last token).
    return f"{x0},{y0} {x1},{y0} {x1},{y1} {x0},{y1} "


def _svg() -> str:
    parts = [f'<svg width="{W}" height="{H}" xmlns="http://www.w3.org/2000/svg">']
    for w in _WALLS:
        parts.append(f'<g id="Wall"><polygon points="{_rect_points(*w)}"/></g>')
    for name, r in _ROOMS:
        parts.append(f'<g class="Space {name} "><polygon points="{_rect_points(*r)}"/></g>')
    parts.append(f'<g id="Door"><polygon points="{_rect_points(*_DOOR)}"/></g>')
    parts.append(f'<g id="Window"><polygon points="{_rect_points(*_WINDOW)}"/></g>')
    parts.append("</svg>")
    return "\n".join(parts)


def _raster() -> np.ndarray:
    img = np.full((H, W, 3), 255, np.uint8)
    for x0, y0, x1, y1 in _WALLS:
        cv2.rectangle(img, (x0, y0), (x1, y1), (30, 30, 30), thickness=-1)
    # Window drawn as a lighter double line, door left as a gap (open).
    wx0, wy0, wx1, wy1 = _WINDOW
    cv2.rectangle(img, (wx0, wy0), (wx1, wy1), (120, 120, 120), thickness=-1)
    return img


def make_sample(folder: Path) -> Path:
    """Write F1_scaled.png + model.svg into ``folder`` and return it."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "model.svg").write_text(_svg())
    cv2.imwrite(str(folder / "F1_scaled.png"), _raster())
    return folder


if __name__ == "__main__":
    import sys

    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/samples/synthetic")
    make_sample(dest)
    print("wrote synthetic sample to", dest)
