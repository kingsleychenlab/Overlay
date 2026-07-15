"""Generate demo before/after sample pairs for the frontend.

CubiCasa has no real revision pairs, so we synthesize a believable one from a
real plan's annotation: generate an edited "after" graph, run the actual diff
engine on (before, after), and render both graphs as neutral technical line
drawings (transparent PNGs -- light linework that sits in the dark viewport).
The colored change highlights are NOT baked in; the UI draws them as a separate
SVG layer. Writes into frontend/public/samples/<id>/.

    python scripts/make_sample_pair.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overlay.adapters import FloorplanAdapter
from overlay.data.cubicasa import CubiCasaSample, load_ground_truth
from overlay.diff import diff_graphs
from overlay.graph import ElementGraph
from overlay.revision import default_config, generate_revision

ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = ROOT / "data" / "cubicasa5k"
SAMPLES_DIR = ROOT / "frontend" / "public" / "samples"

# (id, title, cubicasa relative folder, revision seed)
SAMPLES = [
    ("apartment", "Apartment · 2-bed", "high_quality/3858", 7),
    ("residence", "Residence · single floor", "high_quality/1245", 4),
]

INK = (214, 213, 210)     # light neutral linework (BGR)
FAINT = (120, 116, 110)   # fainter for room outlines


def render_neutral(graph: ElementGraph, size: tuple[int, int]) -> np.ndarray:
    """Render a graph as light linework on a transparent canvas (BGRA)."""
    w, h = size
    canvas = np.zeros((h, w, 4), np.uint8)

    def stroke(pts, color, thickness, closed):
        arr = np.array(pts, np.int32).reshape(-1, 1, 2)
        overlay = np.zeros((h, w, 3), np.uint8)
        cv2.polylines(overlay, [arr], closed, color, thickness, cv2.LINE_AA)
        mask = overlay.any(axis=2)
        canvas[mask, :3] = overlay[mask]
        canvas[mask, 3] = 255

    for n in graph.nodes:
        if n.type in ("wall", "railing") and n.polygon and len(n.polygon) == 2:
            stroke(n.polygon, INK, 2, False)
        elif n.type == "room" and n.polygon:
            stroke(n.polygon, FAINT, 1, True)
        elif n.polygon and len(n.polygon) >= 3:
            stroke(n.polygon, INK, 2, True)
        else:
            b = n.bbox
            stroke([[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]], INK, 2, True)
    return canvas


def build_sample(sample_id: str, title: str, rel: str, seed: int) -> dict:
    sample = CubiCasaSample(DATA_ROOT / rel)
    _, base = load_ground_truth(sample)
    adapter = FloorplanAdapter()

    gen = default_config(seed=seed)
    gen.jitter_std = 0.0  # clean demo: unchanged elements stay identical
    rev = generate_revision(base, gen)
    adapter.build_edges(rev.before)
    adapter.build_edges(rev.after)

    cfg = adapter.diff_config()
    result = diff_graphs(rev.before, rev.after, cfg)

    w, h = base.meta["image_size"]
    out_dir = SAMPLES_DIR / sample_id
    out_dir.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_dir / "before.png"), render_neutral(rev.before, (w, h)))
    cv2.imwrite(str(out_dir / "after.png"), render_neutral(rev.after, (w, h)))

    payload = {
        "id": sample_id,
        "title": title,
        "before": {"graph": rev.before.to_dict(), "image_size": [w, h], "image": "before.png"},
        "after": {"graph": rev.after.to_dict(), "image_size": [w, h], "image": "after.png"},
        "changes": [c.to_dict() for c in result.changes],
        "counts": result.counts(),
    }
    (out_dir / "diff.json").write_text(json.dumps(payload))
    print(f"  {sample_id}: {result.counts()}  ({w}x{h}) -> {out_dir}")
    return {"id": sample_id, "title": title, "counts": result.counts()}


def main() -> int:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    index = [build_sample(*s) for s in SAMPLES]
    (SAMPLES_DIR / "index.json").write_text(json.dumps(index, indent=2))
    print(f"wrote {SAMPLES_DIR / 'index.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
