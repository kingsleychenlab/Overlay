"""Classify the matched/unmatched result into typed changes.

    matched pair, geometry changed  -> modified (position and/or size)
    matched pair, geometry stable   -> unchanged (not reported)
    unmatched in A                  -> removed
    unmatched in B                  -> added

The output ``DiffChange`` mirrors the ground-truth ``Change`` shape so the eval
can compare predictions to ground truth directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from overlay.diff.config import DiffConfig, TypeTolerance
from overlay.diff.matcher import MatchResult, match_graphs
from overlay.graph import ElementGraph, Node

ADDED = "added"
REMOVED = "removed"
MODIFIED = "modified"


@dataclass
class DiffChange:
    kind: str
    element_type: str
    attributes: list[str] = field(default_factory=list)
    a_id: Optional[str] = None
    b_id: Optional[str] = None
    before: Optional[dict] = None
    after: Optional[dict] = None
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "element_type": self.element_type,
            "attributes": self.attributes,
            "a_id": self.a_id,
            "b_id": self.b_id,
            "before": self.before,
            "after": self.after,
            "detail": self.detail,
        }


@dataclass
class DiffResult:
    changes: list[DiffChange]
    match_result: MatchResult

    def counts(self) -> dict[str, int]:
        out = {ADDED: 0, REMOVED: 0, MODIFIED: 0}
        for c in self.changes:
            out[c.kind] += 1
        return out

    def to_dict(self) -> dict:
        return {
            "changes": [c.to_dict() for c in self.changes],
            "matches": self.match_result.to_dict(),
            "counts": self.counts(),
        }


def _relative_area_change(a: Node, b: Node) -> float:
    aa, ab = a.bbox.area, b.bbox.area
    denom = max(aa, ab, 1e-6)
    return abs(aa - ab) / denom


def classify_modification(a: Node, b: Node, tol: TypeTolerance) -> tuple[list[str], dict]:
    """Return (changed_attributes, detail) for a matched pair."""
    attrs: list[str] = []
    detail: dict = {}

    if a.type != b.type:
        attrs.append("type")
        detail["type"] = {"from": a.type, "to": b.type}

    (ax, ay), (bx, by) = a.centroid, b.centroid
    displacement = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
    if tol.position_relevant and displacement > tol.position_tol:
        attrs.append("position")
        detail["displacement_px"] = round(displacement, 1)

    area_change = _relative_area_change(a, b)
    if area_change > tol.size_tol:
        attrs.append("size")
        detail["area_change"] = round(area_change, 3)

    return attrs, detail


def diff_graphs(
    a: ElementGraph, b: ElementGraph, config: DiffConfig, strategy: str = "hungarian"
) -> DiffResult:
    """Diff two graphs into typed changes. ``a`` = before, ``b`` = after.

    ``strategy`` selects the matcher ("hungarian" optimal, "greedy" baseline).
    """
    mr = match_graphs(a, b, config, strategy=strategy)
    changes: list[DiffChange] = []

    for m in mr.matches:
        na = a.node_by_id(m.a_id)
        nb = b.node_by_id(m.b_id)
        tol = config.for_type(na.type)
        attrs, detail = classify_modification(na, nb, tol)
        if not attrs:
            continue  # unchanged
        detail["similarity"] = round(m.similarity, 3)
        changes.append(
            DiffChange(
                kind=MODIFIED,
                element_type=nb.type,
                attributes=attrs,
                a_id=na.id,
                b_id=nb.id,
                before=na.to_dict(),
                after=nb.to_dict(),
                detail=detail,
            )
        )

    for a_id in mr.unmatched_a:
        na = a.node_by_id(a_id)
        changes.append(
            DiffChange(REMOVED, na.type, a_id=a_id, before=na.to_dict())
        )

    for b_id in mr.unmatched_b:
        nb = b.node_by_id(b_id)
        changes.append(
            DiffChange(ADDED, nb.type, b_id=b_id, after=nb.to_dict())
        )

    return DiffResult(changes=changes, match_result=mr)
