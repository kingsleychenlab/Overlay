"""Optimal one-to-one element matching via the Hungarian algorithm.

Matching is done independently per element type (a door never matches a wall).
Within a type we build a similarity matrix over all A×B pairs and solve the
assignment that maximizes total similarity with
``scipy.optimize.linear_sum_assignment``. Assignments whose similarity falls
below the candidacy gate are discarded, leaving their endpoints unmatched
(future added/removed).

Why not greedy nearest-neighbour: greedy locks in the first plausible pair and
cascades errors when several elements shift together; the global assignment is
robust to exactly that.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment

from overlay.diff.config import DiffConfig, TypeTolerance
from overlay.graph import ElementGraph, Node


@dataclass(frozen=True)
class Match:
    a_id: str
    b_id: str
    similarity: float


@dataclass
class MatchResult:
    matches: list[Match]
    unmatched_a: list[str]  # present in A, absent in B -> removed
    unmatched_b: list[str]  # present in B, absent in A -> added

    def to_dict(self) -> dict:
        return {
            "matches": [{"a": m.a_id, "b": m.b_id, "similarity": round(m.similarity, 4)}
                        for m in self.matches],
            "unmatched_a": self.unmatched_a,
            "unmatched_b": self.unmatched_b,
        }


def _centroid_distance(a: Node, b: Node) -> float:
    (ax, ay), (bx, by) = a.centroid, b.centroid
    return math.hypot(ax - bx, ay - by)


def similarity(a: Node, b: Node, tol: TypeTolerance) -> float:
    """Similarity in [0, 1]; 0 means "not a candidate match".

    IoU is the primary signal. When it is below the gate (thin/small elements,
    or a genuine near-miss) we fall back to a centroid-proximity score, but cap
    it below the IoU gate so a real overlap always outranks a mere near-neighbour
    in the assignment.
    """
    if a.type != b.type:
        return 0.0

    dist = _centroid_distance(a, b)
    prox = max(0.0, 1.0 - dist / tol.centroid_gate) if tol.centroid_gate > 0 else 0.0

    if tol.distance_scored:
        return prox  # thin elements: proximity is the only reliable signal

    iou = a.bbox.iou(b.bbox)
    if iou >= tol.iou_gate:
        return iou
    if dist <= tol.centroid_gate:
        # Candidate via proximity, but ranked below any real IoU overlap.
        return min(prox, tol.iou_gate * 0.999)
    return 0.0


def _similarity_matrix(a_nodes: list[Node], b_nodes: list[Node], tol: TypeTolerance) -> np.ndarray:
    sim = np.zeros((len(a_nodes), len(b_nodes)), dtype=float)
    for i, na in enumerate(a_nodes):
        for j, nb in enumerate(b_nodes):
            sim[i, j] = similarity(na, nb, tol)
    return sim


def _result_from_pairs(
    a_nodes: list[Node], b_nodes: list[Node],
    matched_a: set[int], matched_b: set[int], matches: list[Match],
) -> MatchResult:
    return MatchResult(
        matches=matches,
        unmatched_a=[n.id for i, n in enumerate(a_nodes) if i not in matched_a],
        unmatched_b=[n.id for j, n in enumerate(b_nodes) if j not in matched_b],
    )


def _match_type_hungarian(a_nodes, b_nodes, tol: TypeTolerance) -> MatchResult:
    sim = _similarity_matrix(a_nodes, b_nodes, tol)
    # Maximize total similarity == minimize negative similarity.
    row_idx, col_idx = linear_sum_assignment(-sim)

    matches: list[Match] = []
    matched_a: set[int] = set()
    matched_b: set[int] = set()
    for i, j in zip(row_idx, col_idx):
        if sim[i, j] <= 0.0:
            continue  # assignment is not a real candidate
        matches.append(Match(a_nodes[i].id, b_nodes[j].id, float(sim[i, j])))
        matched_a.add(i)
        matched_b.add(j)
    return _result_from_pairs(a_nodes, b_nodes, matched_a, matched_b, matches)


def _match_type_greedy(a_nodes, b_nodes, tol: TypeTolerance) -> MatchResult:
    """Baseline: assign each A its best still-available B, in order.

    Demonstrates the cascading-error failure mode the Hungarian solver avoids:
    an early element can grab the B that a later element needed, forcing a chain
    of mis-assignments.
    """
    sim = _similarity_matrix(a_nodes, b_nodes, tol)
    matches: list[Match] = []
    matched_a: set[int] = set()
    matched_b: set[int] = set()
    for i in range(len(a_nodes)):
        best_j, best_s = -1, 0.0
        for j in range(len(b_nodes)):
            if j in matched_b:
                continue
            if sim[i, j] > best_s:
                best_s, best_j = sim[i, j], j
        if best_j >= 0:
            matches.append(Match(a_nodes[i].id, b_nodes[best_j].id, float(best_s)))
            matched_a.add(i)
            matched_b.add(best_j)
    return _result_from_pairs(a_nodes, b_nodes, matched_a, matched_b, matches)


_STRATEGIES = {"hungarian": _match_type_hungarian, "greedy": _match_type_greedy}


def _match_type(a_nodes, b_nodes, tol: TypeTolerance, strategy: str) -> MatchResult:
    if not a_nodes or not b_nodes:
        return MatchResult([], [n.id for n in a_nodes], [n.id for n in b_nodes])
    return _STRATEGIES[strategy](a_nodes, b_nodes, tol)


def match_graphs(
    a: ElementGraph, b: ElementGraph, config: DiffConfig, strategy: str = "hungarian"
) -> MatchResult:
    """Match nodes of ``a`` to ``b`` type-by-type; merge into one result.

    ``strategy`` is "hungarian" (optimal, default) or "greedy" (baseline).
    """
    if strategy not in _STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}; use one of {list(_STRATEGIES)}")
    types = a.types() | b.types()
    all_matches: list[Match] = []
    all_unmatched_a: list[str] = []
    all_unmatched_b: list[str] = []

    for t in sorted(types):
        a_t = [n for n in a.nodes if n.type == t]
        b_t = [n for n in b.nodes if n.type == t]
        res = _match_type(a_t, b_t, config.for_type(t), strategy)
        all_matches.extend(res.matches)
        all_unmatched_a.extend(res.unmatched_a)
        all_unmatched_b.extend(res.unmatched_b)

    return MatchResult(all_matches, all_unmatched_a, all_unmatched_b)
