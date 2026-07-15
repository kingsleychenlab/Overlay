from pathlib import Path

from overlay.adapters import FloorplanAdapter
from overlay.data.cubicasa import CubiCasaSample, load_ground_truth, parse_svg
from overlay.detection import ClassicalFloorplanDetector
from tests.synthetic import make_sample


def test_parse_svg_ground_truth(tmp_path: Path):
    folder = make_sample(tmp_path / "s")
    img, gt = load_ground_truth(CubiCasaSample(folder))

    counts: dict[str, int] = {}
    for n in gt.nodes:
        counts[n.type] = counts.get(n.type, 0) + 1
    assert counts["wall"] == 6
    assert counts["room"] == 2
    assert counts["door"] == 1
    assert counts["window"] == 1
    # Room labels survive parsing.
    labels = {n.attributes.get("label") for n in gt.nodes_of_type("room")}
    assert labels == {"Bedroom", "LivingRoom"}
    # Graph is aligned to the raster.
    assert gt.meta["image_size"] == [img.shape[1], img.shape[0]]


def test_adapter_builds_edges(tmp_path: Path):
    folder = make_sample(tmp_path / "s")
    _, gt = load_ground_truth(CubiCasaSample(folder))
    FloorplanAdapter().build_edges(gt)
    # Two adjacent rooms -> at least one adjacency edge; door borders a room.
    relations = {e.relation for e in gt.edges}
    assert "adjacent_to" in relations
    assert "connects" in relations


def test_classical_detector_finds_walls_and_rooms(tmp_path: Path):
    folder = make_sample(tmp_path / "s")
    img, _ = load_ground_truth(CubiCasaSample(folder))
    det = ClassicalFloorplanDetector().detect(img)

    types = {n.type for n in det.nodes}
    assert "wall" in types
    assert "room" in types
    # Two enclosed rooms should be recoverable from the synthetic plan.
    n_rooms = sum(1 for n in det.nodes if n.type == "room")
    assert n_rooms >= 2
    assert det.meta["detector"] == "classical-cv-v1"
