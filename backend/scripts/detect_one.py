"""Phase 1 entrypoint: run detection on a single floor plan and validate.

Loads one CubiCasa sample (or an arbitrary image), runs the classical detector,
writes the detected typed graph as JSON, and renders overlays for visual
validation -- including a side-by-side against the ground-truth annotation when
a CubiCasa sample is used.

Usage:
    python scripts/detect_one.py                      # first sample under data root
    python scripts/detect_one.py --sample PATH        # specific CubiCasa folder
    python scripts/detect_one.py --image  PATH        # arbitrary raster (no GT)
    python scripts/detect_one.py --data-root PATH --out PATH
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2

# Allow running as a script without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overlay.adapters import FloorplanAdapter
from overlay.data.cubicasa import (
    CubiCasaSample,
    find_samples,
    load_ground_truth,
)
from overlay.detection import ClassicalFloorplanDetector
from overlay.graph import ElementGraph
from overlay.viz import counts_by_type, draw_graph

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[2] / "data" / "cubicasa5k"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "data" / "out"


def _write_json(graph: ElementGraph, path: Path) -> None:
    path.write_text(json.dumps(graph.to_dict(), indent=2))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", type=Path, help="CubiCasa sample folder")
    ap.add_argument("--image", type=Path, help="Arbitrary raster image (no ground truth)")
    ap.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    adapter = FloorplanAdapter()
    detector = ClassicalFloorplanDetector()

    gt_graph: ElementGraph | None = None

    if args.image:
        image = cv2.imread(str(args.image))
        if image is None:
            print(f"error: could not read image {args.image}", file=sys.stderr)
            return 2
        stem = args.image.stem
    else:
        if args.sample:
            sample = CubiCasaSample(args.sample)
            if not sample.is_complete():
                print(f"error: incomplete sample {args.sample}", file=sys.stderr)
                return 2
        else:
            samples = find_samples(args.data_root, limit=1)
            if not samples:
                print(
                    f"error: no CubiCasa samples under {args.data_root}. "
                    "Is the dataset downloaded/extracted?",
                    file=sys.stderr,
                )
                return 2
            sample = samples[0]
        print(f"sample: {sample.folder}")
        image, gt_graph = load_ground_truth(sample)
        adapter.build_edges(gt_graph)
        stem = sample.name

    # --- detection --------------------------------------------------------
    det_graph = detector.detect(image)
    adapter.build_edges(det_graph)

    # --- outputs ----------------------------------------------------------
    det_json = args.out / f"{stem}.detected.json"
    _write_json(det_graph, det_json)
    det_overlay = draw_graph(image, det_graph, adapter)
    det_png = args.out / f"{stem}.detected.png"
    cv2.imwrite(str(det_png), det_overlay)

    print("\n=== detection ({}) ===".format(detector.name))
    print("nodes:", counts_by_type(det_graph), "edges:", len(det_graph.edges))
    print("wrote:", det_json)
    print("wrote:", det_png)

    if gt_graph is not None:
        gt_json = args.out / f"{stem}.ground_truth.json"
        _write_json(gt_graph, gt_json)
        gt_overlay = draw_graph(image, gt_graph, adapter)
        gt_png = args.out / f"{stem}.ground_truth.png"
        cv2.imwrite(str(gt_png), gt_overlay)
        # Side-by-side for the checkpoint.
        combo = args.out / f"{stem}.compare.png"
        cv2.imwrite(str(combo), cv2.hconcat([gt_overlay, det_overlay]))
        print("\n=== ground truth (annotation) ===")
        print("nodes:", counts_by_type(gt_graph), "edges:", len(gt_graph.edges))
        print("wrote:", gt_json)
        print("wrote:", gt_png)
        print("wrote:", combo, "(left=ground truth, right=detection)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
