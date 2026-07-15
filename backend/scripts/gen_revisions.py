"""Phase 2 entrypoint: synthesize before/after revision pairs + ground truth.

For each base floor plan (a CubiCasa annotation, or the bundled synthetic
sample) this writes:

    <name>.before.json / <name>.after.json   the two graphs
    <name>.changes.json                       ground-truth change list
    <name>.revision.png                       before | after | GT-change overlay

The GT-change overlay colors every ground-truth change (green=added,
red=removed, yellow=modified) so the generator can be validated by eye before
it is used to score the matcher in Phase 3.

Usage:
    python scripts/gen_revisions.py --sample data/samples/synthetic
    python scripts/gen_revisions.py --data-root data/cubicasa5k --n 20 --seed 0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overlay.adapters import FloorplanAdapter
from overlay.data.cubicasa import CubiCasaSample, find_samples, load_ground_truth
from overlay.graph import ElementGraph, Node
from overlay.revision import RevisionResult, default_config, generate_revision
from overlay.viz import draw_graph

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[2] / "data" / "cubicasa5k"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "data" / "revisions"

CHANGE_COLORS_BGR = {
    "added": (0, 200, 0),      # green
    "removed": (0, 0, 255),    # red
    "modified": (0, 215, 255),  # yellow
}


def _blank(size: tuple[int, int]) -> np.ndarray:
    w, h = size
    return np.full((h, w, 3), 255, np.uint8)


def _draw_node_outline(img: np.ndarray, node: Node, color, thickness=2) -> None:
    if node.polygon and len(node.polygon) >= 2:
        pts = np.array(node.polygon, dtype=np.int32).reshape(-1, 1, 2)
        closed = len(node.polygon) >= 3
        cv2.polylines(img, [pts], isClosed=closed, color=color, thickness=thickness)
    else:
        b = node.bbox
        cv2.rectangle(img, (int(b.x0), int(b.y0)), (int(b.x1), int(b.y1)), color, thickness)


def render_changes(res: RevisionResult, size: tuple[int, int]) -> np.ndarray:
    """Draw the after graph faintly, then GT changes colored by kind."""
    canvas = _blank(size)
    for n in res.after.nodes:  # context, faint gray
        _draw_node_outline(canvas, n, (200, 200, 200), thickness=1)
    for c in res.changes:
        color = CHANGE_COLORS_BGR[c.kind]
        node = Node.from_dict(c.after if c.after else c.before)
        _draw_node_outline(canvas, node, color, thickness=2)
        cx, cy = node.centroid
        cv2.putText(canvas, c.kind, (int(cx) - 12, int(cy) - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)
    return canvas


def _base_image(sample: CubiCasaSample | None, size: tuple[int, int]):
    if sample is not None:
        img, _ = load_ground_truth(sample)
        return img
    return _blank(size)


def process(base: ElementGraph, name: str, out: Path, seed: int,
            sample: CubiCasaSample | None) -> dict:
    adapter = FloorplanAdapter()
    adapter.build_edges(base)
    res = generate_revision(base, default_config(seed=seed))
    adapter.build_edges(res.after)

    size = tuple(base.meta.get("image_size") or _infer_size(base))
    (out / f"{name}.before.json").write_text(json.dumps(res.before.to_dict(), indent=2))
    (out / f"{name}.after.json").write_text(json.dumps(res.after.to_dict(), indent=2))
    (out / f"{name}.changes.json").write_text(
        json.dumps([c.to_dict() for c in res.changes], indent=2)
    )

    img = _base_image(sample, size)
    before_ov = draw_graph(img, res.before, adapter, draw_labels=False)
    after_ov = draw_graph(img, res.after, adapter, draw_labels=False)
    changes_ov = render_changes(res, size)
    combo = cv2.hconcat([before_ov, after_ov, changes_ov])
    cv2.imwrite(str(out / f"{name}.revision.png"), combo)

    counts = {"added": 0, "removed": 0, "modified": 0}
    for c in res.changes:
        counts[c.kind] += 1
    return counts


def _infer_size(graph: ElementGraph) -> tuple[int, int]:
    xs = [n.bbox.x1 for n in graph.nodes] or [640]
    ys = [n.bbox.y1 for n in graph.nodes] or [480]
    return int(max(xs)) + 20, int(max(ys)) + 20


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", type=Path, help="Single CubiCasa/synthetic folder")
    ap.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    ap.add_argument("--n", type=int, default=5, help="Number of pairs (data-root mode)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)

    if args.sample:
        samples = [CubiCasaSample(args.sample)]
    else:
        samples = find_samples(args.data_root, limit=args.n)
        if not samples:
            print(f"error: no samples under {args.data_root}", file=sys.stderr)
            return 2

    total = {"added": 0, "removed": 0, "modified": 0}
    for i, sample in enumerate(samples):
        _, base = load_ground_truth(sample)
        counts = process(base, sample.name, args.out, args.seed + i, sample)
        for k, v in counts.items():
            total[k] += v
        print(f"[{i+1}/{len(samples)}] {sample.name}: {counts}")

    print(f"\ngenerated {len(samples)} pair(s) -> {args.out}")
    print(f"total ground-truth changes: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
