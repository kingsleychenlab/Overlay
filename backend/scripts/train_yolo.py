"""Fine-tune YOLOv8 for door/window detection on the CubiCasa YOLO dataset.

    python scripts/train_yolo.py --epochs 40 --model yolov8n.pt
    python scripts/train_yolo.py --epochs 1 --limit-smoke   # pipeline smoke test

Trains on Apple MPS when available. Writes weights under runs/ and copies the
best checkpoint to models/openings_yolov8n.pt for the detector to load.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data" / "yolo" / "data.yaml"
MODELS_DIR = ROOT / "backend" / "models"


def _device() -> str:
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "0"
    return "cpu"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA)
    ap.add_argument("--model", default="yolov8n.pt")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--fraction", type=float, default=1.0,
                    help="Fraction of the training set to use (speed vs. coverage)")
    ap.add_argument("--cache", default="disk",
                    help="ultralytics image cache: 'disk', 'ram', or 'false'")
    ap.add_argument("--patience", type=int, default=10)
    ap.add_argument("--name", default="openings")
    ap.add_argument("--device", default=None)
    args = ap.parse_args()

    from ultralytics import YOLO

    device = args.device or _device()
    print(f"training {args.model} on device={device}, data={args.data}")

    cache: object = args.cache
    if str(args.cache).lower() in ("false", "0", "none"):
        cache = False

    model = YOLO(args.model)
    result = model.train(
        data=str(args.data),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        fraction=args.fraction,
        cache=cache,
        device=device,
        name=args.name,
        project=str(ROOT / "runs"),
        patience=args.patience,
        verbose=True,
    )

    # Copy best weights somewhere stable for inference.
    best = Path(result.save_dir) / "weights" / "best.pt"
    if best.exists():
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        dst = MODELS_DIR / "openings_yolov8n.pt"
        shutil.copy(best, dst)
        print(f"\nbest weights -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
