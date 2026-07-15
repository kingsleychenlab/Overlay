"""Randomized revision generator + ground-truth change labels.

The transform primitives (translate / scale / jitter / duplicate) are
domain-agnostic -- they operate on :class:`Node` geometry only. Which element
*types* are eligible for which edit is configuration (``OpSpec``), so the same
engine produces sensible edits for floor plans now and other schematics later.

Model of a revision:
  * version A ("before") = the pristine base graph.
  * version B ("after")  = every kept element re-detected with small jitter,
    plus a handful of deliberate edits (remove / move / resize / add).

Jitter is deliberately kept below the diff's "modified" tolerance so unchanged
elements stay unchanged; deliberate moves (20-40px) sit well above it. After
ids are freshly assigned and shuffled so a matcher cannot cheat via id or order.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from overlay.graph import BBox, ElementGraph, Node


# ---------------------------------------------------------------------------
# Ground-truth change record
# ---------------------------------------------------------------------------

# Change kinds match the classifier's output vocabulary.
ADDED = "added"
REMOVED = "removed"
MODIFIED = "modified"


@dataclass
class Change:
    """One ground-truth change between before and after.

    ``attributes`` lists what changed for a MODIFIED element (subset of
    {"position", "size", "type"}). ``before``/``after`` hold the relevant node
    as a plain dict so a change is fully self-describing when serialized.
    Comparison to predictions is geometric (type + spatial overlap), never by
    id, so ids here are only for provenance/UI highlighting.
    """

    kind: str
    element_type: str
    attributes: list[str] = field(default_factory=list)
    before: Optional[dict] = None
    after: Optional[dict] = None
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "element_type": self.element_type,
            "attributes": self.attributes,
            "before": self.before,
            "after": self.after,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Change":
        return cls(
            kind=d["kind"],
            element_type=d["element_type"],
            attributes=d.get("attributes", []),
            before=d.get("before"),
            after=d.get("after"),
            detail=d.get("detail", {}),
        )


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass
class OpSpec:
    """One kind of edit and which elements it applies to.

    Attributes:
        kind: "remove" | "move" | "resize" | "add".
        types: element types eligible for this op.
        count: inclusive (min, max) number of elements to edit.
        move_px / resize_factor / add_offset_px: op-specific magnitude ranges.
    """

    kind: str
    types: tuple[str, ...]
    count: tuple[int, int]
    move_px: tuple[float, float] = (20.0, 40.0)
    # A resize edit changes each linear dimension by a magnitude in this range,
    # grow or shrink chosen at random. The floor is kept above the diff's size
    # tolerance so a "resize" is always a genuine, detectable change (not a
    # sub-threshold nudge that would be ambiguously labeled).
    resize_delta: tuple[float, float] = (0.2, 0.4)
    add_offset_px: tuple[float, float] = (25.0, 60.0)


@dataclass
class RevisionConfig:
    ops: list[OpSpec]
    jitter_std: float = 1.5   # px of per-node detection noise on kept elements
    seed: Optional[int] = None


def default_config(seed: Optional[int] = None) -> RevisionConfig:
    """Floor-plan revision profile matching the project's example edits."""
    return RevisionConfig(
        ops=[
            OpSpec("remove", types=("wall", "window", "door"), count=(1, 2)),
            OpSpec("move", types=("door", "window", "fixture"), count=(1, 2)),
            OpSpec("resize", types=("room",), count=(1, 1)),
            OpSpec("add", types=("window", "door", "fixture"), count=(1, 1)),
        ],
        jitter_std=1.5,
        seed=seed,
    )


# ---------------------------------------------------------------------------
# Geometry transforms (domain-agnostic; operate on Node geometry)
# ---------------------------------------------------------------------------

def _points_of(node: Node) -> list[list[float]]:
    """Node outline as points; falls back to bbox corners when no polygon."""
    if node.polygon:
        return [list(p) for p in node.polygon]
    b = node.bbox
    return [[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]]


def _rebuild(node: Node, pts: list[list[float]]) -> Node:
    node.polygon = [[float(x), float(y)] for x, y in pts]
    node.bbox = BBox.from_points([(p[0], p[1]) for p in pts])
    return node


def translate_node(node: Node, dx: float, dy: float) -> Node:
    return _rebuild(node, [[p[0] + dx, p[1] + dy] for p in _points_of(node)])


def scale_node(node: Node, factor: float) -> Node:
    cx, cy = node.centroid
    pts = [[cx + (p[0] - cx) * factor, cy + (p[1] - cy) * factor] for p in _points_of(node)]
    return _rebuild(node, pts)


def jitter_node(node: Node, rng: random.Random, std: float) -> Node:
    if std <= 0:
        return node
    return translate_node(node, rng.gauss(0, std), rng.gauss(0, std))


def _offset(rng: random.Random, lo_hi: tuple[float, float]) -> tuple[float, float, float]:
    """Random (dx, dy, distance) offset with distance in ``lo_hi`` px."""
    dist = rng.uniform(*lo_hi)
    ang = rng.uniform(0, 2 * math.pi)
    return dist * math.cos(ang), dist * math.sin(ang), dist


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

@dataclass
class RevisionResult:
    before: ElementGraph
    after: ElementGraph
    changes: list[Change]

    def to_dict(self) -> dict:
        return {
            "before": self.before.to_dict(),
            "after": self.after.to_dict(),
            "changes": [c.to_dict() for c in self.changes],
        }


def _sample_count(rng: random.Random, lo_hi: tuple[int, int], available: int) -> int:
    lo, hi = lo_hi
    return min(rng.randint(lo, hi), available)


def generate_revision(base: ElementGraph, config: RevisionConfig) -> RevisionResult:
    """Produce a (before, after, ground-truth-changes) triple from ``base``."""
    rng = random.Random(config.seed)

    before = ElementGraph.from_dict(base.to_dict())  # pristine copy
    before.meta = {**base.meta, "revision_role": "before"}

    # Clone every base node into an "after" candidate with detection jitter.
    keep: dict[str, Optional[Node]] = {}
    for n in before.nodes:
        clone = Node.from_dict(n.to_dict())
        jitter_node(clone, rng, config.jitter_std)
        keep[n.id] = clone

    changes: list[Change] = []
    edited: set[str] = set()          # base ids already consumed by an op
    added_nodes: list[Node] = []
    # (Change, live Node) pairs whose `after` dict must be finalized after
    # nodes are re-ided, so the ground truth references real after-graph ids.
    pending: list[tuple[Change, Node]] = []

    def eligible(types: tuple[str, ...]) -> list[str]:
        return [
            n.id
            for n in before.nodes
            if n.type in types and n.id not in edited and keep.get(n.id) is not None
        ]

    for op in config.ops:
        ids = eligible(op.types)
        rng.shuffle(ids)
        k = _sample_count(rng, op.count, len(ids))

        for base_id in ids[:k]:
            base_node = before.node_by_id(base_id)
            edited.add(base_id)

            if op.kind == "remove":
                keep[base_id] = None
                changes.append(Change(REMOVED, base_node.type, before=base_node.to_dict()))

            elif op.kind == "move":
                node = keep[base_id]
                from_pt = list(node.centroid)
                dx, dy, dist = _offset(rng, op.move_px)
                translate_node(node, dx, dy)
                ch = Change(
                    MODIFIED, node.type, attributes=["position"],
                    before=base_node.to_dict(),
                    detail={"displacement_px": round(dist, 1),
                            "from": [round(v, 1) for v in from_pt],
                            "to": [round(v, 1) for v in node.centroid]},
                )
                changes.append(ch)
                pending.append((ch, node))

            elif op.kind == "resize":
                node = keep[base_id]
                mag = rng.uniform(*op.resize_delta)
                factor = (1.0 - mag) if rng.random() < 0.5 else (1.0 + mag)
                scale_node(node, factor)
                ch = Change(
                    MODIFIED, node.type, attributes=["size"],
                    before=base_node.to_dict(),
                    detail={"scale_factor": round(factor, 3)},
                )
                changes.append(ch)
                pending.append((ch, node))

            elif op.kind == "add":
                dx, dy, _ = _offset(rng, op.add_offset_px)
                new = Node.from_dict(base_node.to_dict())
                translate_node(new, dx, dy)
                added_nodes.append(new)
                ch = Change(ADDED, new.type)
                changes.append(ch)
                pending.append((ch, new))
            else:
                raise ValueError(f"unknown op kind: {op.kind}")

    # Assemble the after graph: surviving clones + additions, freshly re-ided
    # and shuffled so id/order carry no matching signal.
    after_nodes = [n for n in keep.values() if n is not None] + added_nodes
    rng.shuffle(after_nodes)
    for i, n in enumerate(after_nodes):
        n.id = f"n{i}"

    # Now that ids are final, snapshot each edited node into its change record.
    for ch, node in pending:
        ch.after = node.to_dict()

    after = ElementGraph(nodes=after_nodes, meta={**base.meta, "revision_role": "after"})
    return RevisionResult(before=before, after=after, changes=changes)
