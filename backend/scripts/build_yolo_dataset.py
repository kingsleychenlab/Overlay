"""Materialize a YOLO door/window dataset from CubiCasa5k.

    python scripts/build_yolo_dataset.py --data-root data/cubicasa5k --out data/yolo
    python scripts/build_yolo_dataset.py --limit 300      # quick subset
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overlay.detection.dataset import YOLO_CLASSES, build_dataset

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_ROOT = ROOT / "data" / "cubicasa5k"
DEFAULT_OUT = ROOT / "data" / "yolo"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--limit", type=int, default=None,
                    help="Max samples per split (for quick runs)")
    args = ap.parse_args()

    stats = build_dataset(args.data_root, args.out, YOLO_CLASSES, args.limit)
    print("classes:", YOLO_CLASSES)
    for split, s in stats.items():
        print(f"  {split}: {s['images']} images, {s['objects']} objects")
    print("data.yaml:", args.out / "data.yaml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
