"""API service tests (structure-only, no YOLO, so they run without weights)."""

from pathlib import Path

import pytest

from overlay.api.service import DiffService
from tests.synthetic import make_sample


def _png_bytes(tmp_path: Path) -> bytes:
    folder = make_sample(tmp_path / "s")
    return (folder / "F1_scaled.png").read_bytes()


def test_config_exposes_types_and_colors():
    cfg = DiffService(use_yolo=False).config()
    assert "door" in cfg["colors"]
    assert cfg["change_colors"]["added"].startswith("#")
    assert set(cfg["element_types"]) >= {"wall", "room", "door", "window"}


def test_diff_identical_images_has_no_changes(tmp_path: Path):
    png = _png_bytes(tmp_path)
    out = DiffService(use_yolo=False).diff(png, png)
    assert out["counts"] == {"added": 0, "removed": 0, "modified": 0}
    assert out["before"]["image_size"] == [480, 360]
    assert len(out["before"]["graph"]["nodes"]) > 0


def test_detect_rejects_non_image():
    with pytest.raises(ValueError):
        DiffService(use_yolo=False).detect(b"definitely not an image")
