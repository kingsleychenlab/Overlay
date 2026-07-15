"""Score predicted changes against synthetic ground truth.

Predictions and ground truth are aligned *geometrically* (same change kind,
same element type, overlapping location) -- never by id -- because in the real
pipeline the diff runs over independently detected graphs whose ids are
unrelated. This yields precision / recall / F1 overall and broken down by change
kind and element type, plus attribute accuracy for modified elements (did we
identify position vs. size correctly).

The headline portfolio number is the overall F1 across a batch of synthetic
revision pairs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional, Protocol

from overlay.graph import BBox

ADDED = "added"
REMOVED = "removed"
MODIFIED = "modified"
KINDS = (ADDED, REMOVED, MODIFIED)


class ChangeLike(Protocol):
    kind: str
    element_type: str
    attributes: list[str]
    before: Optional[dict]
    after: Optional[dict]


# ---------------------------------------------------------------------------
# Metric container
# ---------------------------------------------------------------------------

@dataclass
class PR:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        d = self.tp + self.fp
        return self.tp / d if d else 0.0

    @property
    def recall(self) -> float:
        d = self.tp + self.fn
        return self.tp / d if d else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    def add(self, other: "PR") -> None:
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn

    def to_dict(self) -> dict:
        return {
            "tp": self.tp, "fp": self.fp, "fn": self.fn,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1": round(self.f1, 4),
        }


@dataclass
class EvalReport:
    overall: PR = field(default_factory=PR)
    by_kind: dict[str, PR] = field(default_factory=lambda: {k: PR() for k in KINDS})
    by_type: dict[str, PR] = field(default_factory=dict)
    n_pairs: int = 0
    attr_correct: int = 0
    attr_total: int = 0

    @property
    def attribute_accuracy(self) -> float:
        return self.attr_correct / self.attr_total if self.attr_total else 0.0

    def to_dict(self) -> dict:
        return {
            "n_pairs": self.n_pairs,
            "overall": self.overall.to_dict(),
            "by_kind": {k: v.to_dict() for k, v in self.by_kind.items()},
            "by_type": {k: v.to_dict() for k, v in sorted(self.by_type.items())},
            "attribute_accuracy": round(self.attribute_accuracy, 4),
        }


# ---------------------------------------------------------------------------
# Geometric alignment of predictions to ground truth
# ---------------------------------------------------------------------------

def _rep_bbox(change: ChangeLike) -> BBox:
    nd = change.after if change.after else change.before
    return BBox.from_list(nd["bbox"])


def _overlap(a: BBox, b: BBox, match_iou: float, match_dist: float) -> Optional[float]:
    """Return a match score if a/b plausibly refer to the same element, else None."""
    iou = a.iou(b)
    (ax, ay), (bx, by) = a.centroid, b.centroid
    dist = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
    if iou >= match_iou or dist <= match_dist:
        # Prefer IoU; use proximity as tiebreaker for thin/small elements.
        return iou + max(0.0, 1.0 - dist / max(match_dist, 1e-6)) * 1e-3
    return None


def score_pair(
    gt: list[ChangeLike],
    pred: list[ChangeLike],
    report: EvalReport,
    match_iou: float = 0.3,
    match_dist: float = 25.0,
) -> None:
    """Accumulate one pair's TP/FP/FN (and attribute accuracy) into ``report``."""
    for kind in KINDS:
        gts = [g for g in gt if g.kind == kind]
        preds = [p for p in pred if p.kind == kind]
        used: set[int] = set()

        for g in gts:
            gbox = _rep_bbox(g)
            best_i: Optional[int] = None
            best_score = -1.0
            for i, p in enumerate(preds):
                if i in used or p.element_type != g.element_type:
                    continue
                s = _overlap(gbox, _rep_bbox(p), match_iou, match_dist)
                if s is not None and s > best_score:
                    best_score, best_i = s, i

            if best_i is not None:
                used.add(best_i)
                _tally(report, kind, g.element_type, tp=1)
                if kind == MODIFIED:
                    report.attr_total += 1
                    if set(g.attributes) == set(preds[best_i].attributes):
                        report.attr_correct += 1
            else:
                _tally(report, kind, g.element_type, fn=1)

        for i, p in enumerate(preds):
            if i not in used:
                _tally(report, kind, p.element_type, fp=1)


def _tally(report: EvalReport, kind: str, etype: str, *, tp=0, fp=0, fn=0) -> None:
    cell = PR(tp, fp, fn)
    report.overall.add(cell)
    report.by_kind[kind].add(cell)
    report.by_type.setdefault(etype, PR()).add(cell)


def evaluate(
    pairs: Iterable[tuple[list[ChangeLike], list[ChangeLike]]],
    match_iou: float = 0.3,
    match_dist: float = 25.0,
) -> EvalReport:
    """Evaluate an iterable of (ground_truth_changes, predicted_changes)."""
    report = EvalReport()
    for gt, pred in pairs:
        report.n_pairs += 1
        score_pair(gt, pred, report, match_iou=match_iou, match_dist=match_dist)
    return report
