"""Convert CubiCasa5k annotations into a YOLO detection dataset.

We fine-tune YOLOv8 to detect the two small oriented symbols that classical CV
handles poorly -- doors and windows. Their bounding boxes come straight from the
same ``model.svg`` parser used everywhere else (``parse_svg``), aligned to
``F1_scaled.png``, so labels and training images share one coordinate frame.

Images are symlinked (not copied) into the YOLO layout to avoid duplicating
several GB. CubiCasa's own train/val split files drive the split.
"""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image

from overlay.data.cubicasa import CubiCasaSample, parse_svg

YOLO_CLASSES = ["door", "window"]


def read_split(root: Path, split_file: str) -> list[str]:
    lines = (Path(root) / split_file).read_text().splitlines()
    return [ln.strip() for ln in lines if ln.strip()]


def graph_to_yolo_lines(graph, img_w: int, img_h: int, classes: list[str]) -> list[str]:
    """YOLO label lines (``cls cx cy w h``, normalized) for detectable types."""
    out: list[str] = []
    for n in graph.nodes:
        if n.type not in classes:
            continue
        cls = classes.index(n.type)
        b = n.bbox
        x0, x1 = max(0.0, min(b.x0, img_w)), max(0.0, min(b.x1, img_w))
        y0, y1 = max(0.0, min(b.y0, img_h)), max(0.0, min(b.y1, img_h))
        w, h = x1 - x0, y1 - y0
        if w < 2 or h < 2:  # drop degenerate boxes
            continue
        out.append(
            f"{cls} {(x0 + x1) / 2 / img_w:.6f} {(y0 + y1) / 2 / img_h:.6f} "
            f"{w / img_w:.6f} {h / img_h:.6f}"
        )
    return out


def _symlink(src: Path, dst: Path) -> None:
    if os.path.lexists(dst):
        os.remove(dst)
    os.symlink(src.resolve(), dst)


def build_dataset(
    root: Path,
    out_dir: Path,
    classes: list[str] = YOLO_CLASSES,
    limit_per_split: int | None = None,
) -> dict:
    """Materialize a YOLO dataset under ``out_dir``; return per-split counts."""
    root, out = Path(root), Path(out_dir)
    for sub in ("images/train", "images/val", "labels/train", "labels/val"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    stats = {"train": {"images": 0, "objects": 0}, "val": {"images": 0, "objects": 0}}
    for split, fname in (("train", "train.txt"), ("val", "val.txt")):
        folders = read_split(root, fname)
        if limit_per_split:
            folders = folders[:limit_per_split]
        for rel in folders:
            sample = CubiCasaSample(root / rel.strip("/"))
            if not sample.is_complete():
                continue
            try:
                with Image.open(sample.scaled_png) as im:  # header read, no decode
                    w, h = im.size
            except Exception:
                continue
            # Raw coords are already in F1_scaled pixel space; (w, h) is only
            # used to normalize the YOLO boxes.
            graph = parse_svg(sample.svg)
            lines = graph_to_yolo_lines(graph, w, h, classes)

            uid = rel.strip("/").replace("/", "_")
            _symlink(sample.scaled_png, out / f"images/{split}/{uid}.png")
            (out / f"labels/{split}/{uid}.txt").write_text("\n".join(lines))
            stats[split]["images"] += 1
            stats[split]["objects"] += len(lines)

    names = "".join(f"  {i}: {c}\n" for i, c in enumerate(classes))
    (out / "data.yaml").write_text(
        f"path: {out.resolve()}\ntrain: images/train\nval: images/val\n"
        f"nc: {len(classes)}\nnames:\n{names}"
    )
    return stats
