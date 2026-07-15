"""Evaluate a detector's output graph against a ground-truth graph.

Node-level precision/recall per element type: a detected node is a true
positive if it matches a same-type GT node by IoU or centroid proximity
(greedy, best-first). This complements YOLO's own mAP by scoring the *whole*
fusion detector (walls + rooms + openings) in one place, and honestly exposes
where the classical structure detection is weak.
"""

from __future__ import annotations

from overlay.diff.eval import PR
from overlay.graph import ElementGraph, Node


def _dist(a: Node, b: Node) -> float:
    (ax, ay), (bx, by) = a.centroid, b.centroid
    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5


def evaluate_detection(
    gt: ElementGraph,
    det: ElementGraph,
    iou_thr: float = 0.3,
    dist_thr: float = 25.0,
) -> dict[str, PR]:
    """Per-type PR of ``det`` vs ``gt``. Only types present in either graph."""
    report: dict[str, PR] = {}
    types = gt.types() | det.types()
    for t in types:
        gts = [n for n in gt.nodes if n.type == t]
        dets = [n for n in det.nodes if n.type == t]
        pr = PR()
        used: set[int] = set()
        for g in gts:
            best_i, best_score = -1, -1.0
            for i, d in enumerate(dets):
                if i in used:
                    continue
                iou = g.bbox.iou(d.bbox)
                dist = _dist(g, d)
                if iou >= iou_thr or dist <= dist_thr:
                    score = iou + max(0.0, 1.0 - dist / max(dist_thr, 1e-6)) * 1e-3
                    if score > best_score:
                        best_score, best_i = score, i
            if best_i >= 0:
                used.add(best_i)
                pr.tp += 1
            else:
                pr.fn += 1
        pr.fp += len(dets) - len(used)
        report[t] = pr
    return report


def merge_reports(reports: list[dict[str, PR]]) -> dict[str, PR]:
    """Sum per-type PR across many samples."""
    out: dict[str, PR] = {}
    for r in reports:
        for t, pr in r.items():
            out.setdefault(t, PR()).add(pr)
    return out
