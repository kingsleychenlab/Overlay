"""Domain-agnostic typed graph for structured diagram elements.

This module is intentionally free of any floor-plan (or P&ID, circuit, etc.)
specific logic. A ``Node`` is just a typed element with a bounding box, a
centroid, and a free-form attribute bag; an ``Edge`` is a typed relation
between two nodes. Domain specifics (what element types exist, how adjacency
is defined) live in the ``overlay.adapters`` layer.

The representation serializes cleanly to/from JSON so the same structure can
cross the API boundary and be diffed on either side.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Iterable, Iterator, Optional


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BBox:
    """Axis-aligned bounding box in image pixel coordinates.

    Stored as (x0, y0) top-left and (x1, y1) bottom-right with x1 >= x0 and
    y1 >= y0. All geometry used by the matcher/differ is expressed through
    this type so the diff core never touches raw point lists.
    """

    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        # Normalize so callers can pass corners in any order. Capture originals
        # before mutating, otherwise the second min/max reads a changed field.
        x0, y0, x1, y1 = self.x0, self.y0, self.x1, self.y1
        object.__setattr__(self, "x0", min(x0, x1))
        object.__setattr__(self, "y0", min(y0, y1))
        object.__setattr__(self, "x1", max(x0, x1))
        object.__setattr__(self, "y1", max(y0, y1))

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def centroid(self) -> tuple[float, float]:
        return ((self.x0 + self.x1) / 2.0, (self.y0 + self.y1) / 2.0)

    def iou(self, other: "BBox") -> float:
        """Intersection-over-union with another box. 0.0 when disjoint."""
        ix0 = max(self.x0, other.x0)
        iy0 = max(self.y0, other.y0)
        ix1 = min(self.x1, other.x1)
        iy1 = min(self.y1, other.y1)
        iw = max(0.0, ix1 - ix0)
        ih = max(0.0, iy1 - iy0)
        inter = iw * ih
        if inter <= 0.0:
            return 0.0
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0

    def to_list(self) -> list[float]:
        return [self.x0, self.y0, self.x1, self.y1]

    @classmethod
    def from_list(cls, v: Iterable[float]) -> "BBox":
        x0, y0, x1, y1 = v
        return cls(float(x0), float(y0), float(x1), float(y1))

    @classmethod
    def from_points(cls, points: Iterable[tuple[float, float]]) -> "BBox":
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        return cls(min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------------------
# Graph elements
# ---------------------------------------------------------------------------

@dataclass
class Node:
    """A single detected/annotated element.

    ``type`` is a domain string (e.g. "wall", "door", "room"). ``polygon`` is
    the optional exact outline (list of [x, y]); ``bbox`` is always present and
    is what the matcher uses. ``attributes`` carries anything domain-specific
    (room label, wall thickness, door swing direction, detection score, ...).
    """

    id: str
    type: str
    bbox: BBox
    polygon: Optional[list[list[float]]] = None
    attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def centroid(self) -> tuple[float, float]:
        return self.bbox.centroid

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "bbox": self.bbox.to_list(),
            "centroid": list(self.centroid),
            "polygon": self.polygon,
            "attributes": self.attributes,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Node":
        return cls(
            id=d["id"],
            type=d["type"],
            bbox=BBox.from_list(d["bbox"]),
            polygon=d.get("polygon"),
            attributes=d.get("attributes", {}) or {},
        )


@dataclass
class Edge:
    """A typed relation between two nodes (e.g. "adjacent_to")."""

    source: str
    target: str
    relation: str
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "relation": self.relation,
            "attributes": self.attributes,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Edge":
        return cls(
            source=d["source"],
            target=d["target"],
            relation=d["relation"],
            attributes=d.get("attributes", {}) or {},
        )


@dataclass
class ElementGraph:
    """A typed graph of diagram elements plus optional provenance metadata.

    ``meta`` records where the graph came from (source image path, image size,
    detector version) so downstream stages and the UI can line the graph up
    with pixels.
    """

    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    # --- construction -----------------------------------------------------

    def add_node(self, node: Node) -> Node:
        self.nodes.append(node)
        return node

    def add_edge(self, edge: Edge) -> Edge:
        self.edges.append(edge)
        return edge

    # --- access -----------------------------------------------------------

    def node_by_id(self, node_id: str) -> Optional[Node]:
        for n in self.nodes:
            if n.id == node_id:
                return n
        return None

    def nodes_of_type(self, type_: str) -> Iterator[Node]:
        return (n for n in self.nodes if n.type == type_)

    def types(self) -> set[str]:
        return {n.type for n in self.nodes}

    # --- serialization ----------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "meta": self.meta,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ElementGraph":
        return cls(
            nodes=[Node.from_dict(n) for n in d.get("nodes", [])],
            edges=[Edge.from_dict(e) for e in d.get("edges", [])],
            meta=d.get("meta", {}) or {},
        )

    def __len__(self) -> int:
        return len(self.nodes)
