from overlay.adapters import FloorplanAdapter
from overlay.diff import diff_graphs
from overlay.diff.config import DiffConfig, TypeTolerance
from overlay.diff.matcher import match_graphs
from overlay.graph import BBox, ElementGraph, Node


def _g(*nodes) -> ElementGraph:
    return ElementGraph(nodes=list(nodes))


def test_matcher_prefers_global_optimum_over_greedy():
    # Two A doors and two B doors slightly shifted; greedy-by-first could
    # cross-assign, Hungarian should keep the identity pairing.
    a = _g(
        Node("a0", "door", BBox(0, 0, 10, 10)),
        Node("a1", "door", BBox(30, 0, 40, 10)),
    )
    b = _g(
        Node("b0", "door", BBox(2, 0, 12, 10)),   # near a0
        Node("b1", "door", BBox(31, 0, 41, 10)),  # near a1
    )
    cfg = DiffConfig(default=TypeTolerance(iou_gate=0.2, centroid_gate=30))
    mr = match_graphs(a, b, cfg)
    pairs = {(m.a_id, m.b_id) for m in mr.matches}
    assert pairs == {("a0", "b0"), ("a1", "b1")}
    assert not mr.unmatched_a and not mr.unmatched_b


def test_diff_detects_add_remove_modify():
    a = _g(
        Node("w0", "window", BBox(0, 0, 10, 4)),      # will move
        Node("d0", "door", BBox(50, 0, 60, 10)),      # will be removed
        Node("r0", "room", BBox(0, 0, 100, 100)),     # unchanged
    )
    b = _g(
        Node("x0", "window", BBox(0, 40, 10, 44)),    # window moved down 40px
        Node("x1", "room", BBox(1, 1, 101, 101)),     # room ~unchanged (jitter)
        Node("x2", "fixture", BBox(70, 70, 80, 80)),  # added
    )
    cfg = FloorplanAdapter().diff_config()
    res = diff_graphs(a, b, cfg)
    counts = res.counts()
    assert counts["removed"] == 1   # the door
    assert counts["added"] == 1     # the fixture
    assert counts["modified"] == 1  # the window moved
    moved = [c for c in res.changes if c.kind == "modified"][0]
    assert moved.element_type == "window"
    assert "position" in moved.attributes


def test_unchanged_within_tolerance_not_reported():
    a = _g(Node("r0", "room", BBox(0, 0, 100, 100)))
    b = _g(Node("r1", "room", BBox(2, 2, 101, 101)))  # tiny jitter
    res = diff_graphs(a, b, FloorplanAdapter().diff_config())
    assert res.counts() == {"added": 0, "removed": 0, "modified": 0}
