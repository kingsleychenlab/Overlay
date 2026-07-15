"""Evaluate the fusion detector (classical structure + YOLO openings) vs GT.

Runs the detector on CubiCasa test samples and reports node-level precision /
recall per element type. Honest by construction: openings should score well
(learned), walls/rooms are the heuristic weak spot.

    python scripts/eval_detection.py --n 100
    python scripts/eval_detection.py --n 100 --no-yolo   # structure only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overlay.data.cubicasa import CubiCasaSample, load_ground_truth, load_image
from overlay.detection import ClassicalFloorplanDetector, FloorplanDetector
from overlay.detection.dataset import read_split
from overlay.detection.eval import evaluate_detection, merge_reports

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_ROOT = ROOT / "data" / "cubicasa5k"
DEFAULT_OUT = ROOT / "data" / "eval"
WEIGHTS = ROOT / "backend" / "models" / "openings_yolov8n.pt"


def _build_detector(use_yolo: bool) -> FloorplanDetector:
    openings = None
    if use_yolo:
        from overlay.detection.yolo import YoloOpeningDetector

        det = YoloOpeningDetector(weights=WEIGHTS)
        if det.available():
            openings = det
        else:
            print(f"warning: no YOLO weights at {WEIGHTS}; structure only",
                  file=sys.stderr)
    return FloorplanDetector(structural=ClassicalFloorplanDetector(), openings=openings)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--split", default="test.txt")
    ap.add_argument("--no-yolo", dest="use_yolo", action="store_false")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    folders = read_split(args.data_root, args.split)[: args.n]
    detector = _build_detector(args.use_yolo)

    reports = []
    for i, rel in enumerate(folders):
        sample = CubiCasaSample(args.data_root / rel.strip("/"))
        if not sample.is_complete():
            continue
        try:
            image, gt = load_ground_truth(sample)
        except Exception:
            continue
        det = detector.detect(image)
        reports.append(evaluate_detection(gt, det))
        if (i + 1) % 20 == 0:
            print(f"  ...{i + 1}/{len(folders)}")

    merged = merge_reports(reports)
    print(f"\n=== DETECTION EVAL ({len(reports)} plans, detector={detector.name}) ===")
    print(f"  {'type':<10} {'P':>6} {'R':>6} {'F1':>6}   tp/fp/fn")
    result = {}
    for t in sorted(merged):
        pr = merged[t]
        result[t] = pr.to_dict()
        print(f"  {t:<10} {pr.precision:>6.3f} {pr.recall:>6.3f} {pr.f1:>6.3f}"
              f"   {pr.tp}/{pr.fp}/{pr.fn}")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "detection_eval.json").write_text(json.dumps(result, indent=2))
    print(f"\nwrote {args.out / 'detection_eval.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
