"""Tolerances that govern matching and change classification.

Kept in the diff core as a *schema*; the concrete pixel/fraction values are
supplied per domain by an adapter (see ``FloorplanAdapter.diff_config``). This
keeps the core domain-agnostic while letting each domain tune what "the same
element, just re-scanned" versus "a real change" means at its own scale.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TypeTolerance:
    """Per-element-type thresholds.

    Candidacy (is B the same element as A?):
        A pair is a candidate match if ``IoU >= iou_gate`` OR their centroids
        are within ``centroid_gate`` px. This mirrors the "IoU > 0.5 OR centroid
        distance < threshold" rule and rescues thin elements (walls) whose IoU
        is near zero even when clearly the same.

    Modification (matched, but changed how?):
        * position: centroid moved more than ``position_tol`` px.
        * size: bbox area changed by more than ``size_tol`` (relative).
    """

    iou_gate: float = 0.30
    centroid_gate: float = 30.0
    position_tol: float = 10.0
    size_tol: float = 0.15
    # For thin elements (walls/railings) IoU is unreliable; score matches by
    # centroid proximity instead so Hungarian optimizes something meaningful.
    distance_scored: bool = False
    # Whether a centroid shift counts as a "modified: position" change. Off for
    # thin elements whose centroid is not a stable anchor (a re-routed wall
    # registers as a size/length change instead), which also stops small
    # detection jitter from manufacturing phantom wall "moves".
    position_relevant: bool = True


@dataclass
class DiffConfig:
    default: TypeTolerance = field(default_factory=TypeTolerance)
    per_type: dict[str, TypeTolerance] = field(default_factory=dict)

    def for_type(self, type_: str) -> TypeTolerance:
        return self.per_type.get(type_, self.default)
