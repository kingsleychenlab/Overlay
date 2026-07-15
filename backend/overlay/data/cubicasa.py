"""CubiCasa5k loader and annotation (``model.svg``) parser.

CubiCasa5k ships each floor plan as a folder containing:

    F1_original.png   full-resolution raster
    F1_scaled.png     downscaled raster (what the reference loader trains on)
    model.svg         vector annotation

The SVG groups elements as ``<g>`` nodes:

    <g id="Wall">   ...   <polygon points="x,y x,y ..."/> ...
    <g id="Window"> ...
    <g id="Door">   ...
    <g id="Railing">...
    <g class="Space Bedroom ...">   ... room outline
    <g class="FixedFurniture Sink ...">  ... fixtures/icons

Points are space-separated ``x,y`` pairs in the SVG coordinate frame. This
parser converts that annotation into a domain-agnostic
:class:`~overlay.graph.model.ElementGraph` (the *ground-truth* graph), which is
used both as training/eval reference and as the base for synthetic revision
generation in Phase 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional
from xml.dom import minidom

import cv2
import numpy as np

from overlay.graph import BBox, ElementGraph, Node

# Filenames inside a CubiCasa sample folder.
SCALED_IMAGE = "F1_scaled.png"
ORIGINAL_IMAGE = "F1_original.png"
SVG_NAME = "model.svg"


# ---------------------------------------------------------------------------
# Sample discovery
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CubiCasaSample:
    """Paths for a single CubiCasa floor plan."""

    folder: Path

    @property
    def svg(self) -> Path:
        return self.folder / SVG_NAME

    @property
    def scaled_png(self) -> Path:
        return self.folder / SCALED_IMAGE

    @property
    def original_png(self) -> Path:
        return self.folder / ORIGINAL_IMAGE

    @property
    def name(self) -> str:
        return self.folder.name

    def is_complete(self) -> bool:
        return self.svg.exists() and self.scaled_png.exists()


def find_samples(root: Path, limit: Optional[int] = None) -> list[CubiCasaSample]:
    """Recursively find complete CubiCasa samples under ``root``.

    A folder qualifies if it contains both ``model.svg`` and ``F1_scaled.png``.
    Results are sorted for deterministic ordering.
    """
    root = Path(root)
    samples: list[CubiCasaSample] = []
    for svg_path in sorted(root.rglob(SVG_NAME)):
        sample = CubiCasaSample(svg_path.parent)
        if sample.is_complete():
            samples.append(sample)
            if limit is not None and len(samples) >= limit:
                break
    return samples


# ---------------------------------------------------------------------------
# Low-level SVG helpers
# ---------------------------------------------------------------------------

def _polygon_points(g: minidom.Element) -> Optional[list[tuple[float, float]]]:
    """Return the (x, y) points of the first child ``<polygon>``, or None."""
    for child in g.childNodes:
        if getattr(child, "nodeName", None) == "polygon":
            raw = child.getAttribute("points")
            return _parse_points(raw)
    return None


def _parse_points(raw: str) -> list[tuple[float, float]]:
    """Parse an SVG ``points`` string ("x,y x,y ... ") into (x, y) tuples.

    Robust to malformed tokens (extra commas, stray values): takes the first
    two numeric fields of each comma token and skips anything unparseable.
    """
    pts: list[tuple[float, float]] = []
    for token in raw.strip().split(" "):
        token = token.strip()
        if not token or "," not in token:
            continue
        parts = token.split(",")
        if len(parts) < 2:
            continue
        try:
            pts.append((float(parts[0]), float(parts[1])))
        except ValueError:
            continue
    return pts


def _svg_size(doc: minidom.Document) -> Optional[tuple[float, float]]:
    """Read the root <svg> width/height (pixels), if present."""
    svg_nodes = doc.getElementsByTagName("svg")
    if not svg_nodes:
        return None
    svg = svg_nodes[0]
    try:
        w = float(svg.getAttribute("width").replace("px", "") or "nan")
        h = float(svg.getAttribute("height").replace("px", "") or "nan")
    except ValueError:
        return None
    if np.isnan(w) or np.isnan(h):
        return None
    return w, h


def _class_of(g: minidom.Element) -> str:
    return g.getAttribute("class") or ""


# ---------------------------------------------------------------------------
# SVG -> ElementGraph
# ---------------------------------------------------------------------------

# Map an SVG group to a domain element type. Order matters: id-based checks
# first (Wall/Window/Door/Railing), then class-prefix checks.
def _element_type(g: minidom.Element) -> Optional[str]:
    gid = g.getAttribute("id")
    if gid == "Wall":
        return "wall"
    if gid == "Railing":
        return "railing"
    if gid == "Window":
        return "window"
    if gid == "Door":
        return "door"
    cls = _class_of(g)
    if cls.startswith("Space "):
        return "room"
    if cls.startswith("FixedFurniture "):
        return "fixture"
    return None


def parse_svg(
    svg_path: Path,
    target_size: Optional[tuple[int, int]] = None,
) -> ElementGraph:
    """Parse a CubiCasa ``model.svg`` into a ground-truth :class:`ElementGraph`.

    CubiCasa polygon coordinates are already in ``F1_scaled.png`` pixel space
    (its reference loader indexes the raster with the raw coordinates), so the
    default -- raw, unscaled -- is what aligns with the image. Do NOT pass a
    ``target_size`` for CubiCasa: the SVG's declared width/height describe a
    viewBox with different padding/aspect than F1_scaled, and rescaling to it
    distorts the annotation (this was a real bug that corrupted YOLO labels).

    Args:
        svg_path: path to ``model.svg``.
        target_size: optional (width, height) for the rare case where the target
            raster is a genuine *uniform* rescale of the SVG viewBox. Leave None
            for CubiCasa F1_scaled/F1_original.
    """
    svg_path = Path(svg_path)
    doc = minidom.parse(str(svg_path))

    scale_x = scale_y = 1.0
    svg_size = _svg_size(doc)
    if target_size is not None and svg_size is not None:
        sw, sh = svg_size
        tw, th = target_size
        if sw > 0 and sh > 0:
            scale_x = tw / sw
            scale_y = th / sh

    graph = ElementGraph(
        meta={
            "source": str(svg_path),
            "kind": "ground_truth",
            "svg_size": list(svg_size) if svg_size else None,
            "target_size": list(target_size) if target_size else None,
        }
    )

    counters: dict[str, int] = {}
    for g in doc.getElementsByTagName("g"):
        etype = _element_type(g)
        if etype is None:
            continue
        pts = _polygon_points(g)
        if not pts:
            continue
        if scale_x != 1.0 or scale_y != 1.0:
            pts = [(x * scale_x, y * scale_y) for x, y in pts]

        idx = counters.get(etype, 0)
        counters[etype] = idx + 1

        attrs: dict = {}
        cls = _class_of(g)
        if etype == "room":
            parts = cls.split(" ")
            attrs["label"] = parts[1] if len(parts) > 1 else "Undefined"
        elif etype == "fixture":
            parts = cls.split(" ")
            attrs["label"] = parts[1] if len(parts) > 1 else "Misc"
        elif etype in ("door", "window", "wall", "railing"):
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            attrs["orientation"] = "H" if (max(xs) - min(xs)) >= (max(ys) - min(ys)) else "V"

        node = Node(
            id=f"{etype}_{idx}",
            type=etype,
            bbox=BBox.from_points(pts),
            polygon=[[float(x), float(y)] for x, y in pts],
            attributes=attrs,
        )
        graph.add_node(node)

    return graph


# ---------------------------------------------------------------------------
# High-level convenience
# ---------------------------------------------------------------------------

def load_image(sample: CubiCasaSample, which: str = "scaled") -> np.ndarray:
    """Load a sample raster as an OpenCV BGR array."""
    path = sample.scaled_png if which == "scaled" else sample.original_png
    img = cv2.imread(str(path))
    if img is None:
        raise FileNotFoundError(f"Could not read image: {path}")
    return img


def load_ground_truth(sample: CubiCasaSample) -> tuple[np.ndarray, ElementGraph]:
    """Load F1_scaled.png and its annotation graph, aligned to that raster.

    Coordinates are raw (unscaled) because CubiCasa annotations are already in
    F1_scaled pixel space. Only F1_scaled is supported -- the viewBox does not
    match F1_original's size.
    """
    img = load_image(sample, which="scaled")
    h, w = img.shape[:2]
    graph = parse_svg(sample.svg)  # raw coords == F1_scaled pixels
    graph.meta["image"] = str(sample.scaled_png)
    graph.meta["image_size"] = [w, h]
    return img, graph


def iter_samples(root: Path) -> Iterator[CubiCasaSample]:
    yield from find_samples(root)
