"""Floor-plan domain adapter.

Everything floor-plan-specific lives here: which element types exist, how they
render, and how to derive relational edges (adjacency / connectivity) from raw
geometry. The matching/diffing core in ``overlay.diff`` never imports this
module -- swap this adapter for a P&ID or circuit adapter and the core is
unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from overlay.diff.config import DiffConfig, TypeTolerance
from overlay.graph import Edge, ElementGraph, Node

# Element types this domain recognizes.
ELEMENT_TYPES = ["wall", "railing", "door", "window", "room", "fixture"]

# BGR colors (OpenCV) used when drawing detected/annotated graphs.
TYPE_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "wall": (60, 60, 60),
    "railing": (150, 150, 150),
    "door": (0, 165, 255),      # orange
    "window": (255, 191, 0),    # deep sky blue
    "room": (0, 200, 0),        # green
    "fixture": (203, 0, 203),   # magenta
}


@dataclass
class FloorplanAdapter:
    """Floor-plan configuration + relational edge derivation.

    Attributes:
        adjacency_dilation: how many pixels to grow a room's bbox when testing
            whether two rooms are adjacent (accounts for wall thickness between
            them). Kept as a knob so the same logic works across scan scales.
    """

    adjacency_dilation: float = 8.0
    element_types: list[str] = field(default_factory=lambda: list(ELEMENT_TYPES))

    def color_for(self, type_: str) -> tuple[int, int, int]:
        return TYPE_COLORS_BGR.get(type_, (0, 0, 255))

    # -- diff tolerances ---------------------------------------------------

    def diff_config(self) -> DiffConfig:
        """Floor-plan matching/classification tolerances (px-scale of F1 scans).

        Rooms are large, so tolerate bigger centroid shifts before calling a
        move; doors/windows are small and precise. Walls/railings are thin, so
        they are matched by centroid proximity (IoU is unreliable for them).
        """
        return DiffConfig(
            default=TypeTolerance(),
            per_type={
                "room": TypeTolerance(
                    iou_gate=0.5, centroid_gate=60.0, position_tol=20.0, size_tol=0.12
                ),
                # centroid_gate must exceed the largest deliberate move (~40px)
                # so a moved opening still matches its original (-> modified),
                # while position_tol (>jitter) decides moved vs. unchanged.
                "door": TypeTolerance(
                    iou_gate=0.2, centroid_gate=50.0, position_tol=10.0, size_tol=0.25
                ),
                "window": TypeTolerance(
                    iou_gate=0.2, centroid_gate=50.0, position_tol=10.0, size_tol=0.25
                ),
                "fixture": TypeTolerance(
                    iou_gate=0.3, centroid_gate=50.0, position_tol=12.0, size_tol=0.2
                ),
                "wall": TypeTolerance(
                    distance_scored=True, centroid_gate=18.0, size_tol=0.3,
                    position_relevant=False,
                ),
                "railing": TypeTolerance(
                    distance_scored=True, centroid_gate=18.0, size_tol=0.3,
                    position_relevant=False,
                ),
            },
        )

    # -- relational edges --------------------------------------------------

    def build_edges(self, graph: ElementGraph) -> ElementGraph:
        """Populate ``graph.edges`` with floor-plan relations in place.

        Two relation types for v1:
          * ``adjacent_to`` between rooms whose (dilated) bboxes overlap.
          * ``connects`` between a door/window and the room(s) it borders.

        Uses bbox overlap rather than exact polygon intersection so it stays
        cheap and robust to detection jitter; the diff core does not depend on
        these edges being exact.
        """
        graph.edges.clear()
        rooms = list(graph.nodes_of_type("room"))

        # room <-> room adjacency
        for i in range(len(rooms)):
            for j in range(i + 1, len(rooms)):
                if self._bboxes_adjacent(rooms[i], rooms[j]):
                    graph.add_edge(Edge(rooms[i].id, rooms[j].id, "adjacent_to"))

        # door/window <-> room connectivity
        for opening in list(graph.nodes_of_type("door")) + list(
            graph.nodes_of_type("window")
        ):
            for room in rooms:
                if self._opening_borders_room(opening, room):
                    graph.add_edge(Edge(opening.id, room.id, "connects"))

        return graph

    def _bboxes_adjacent(self, a: Node, b: Node) -> bool:
        d = self.adjacency_dilation
        return not (
            a.bbox.x1 + d < b.bbox.x0
            or b.bbox.x1 + d < a.bbox.x0
            or a.bbox.y1 + d < b.bbox.y0
            or b.bbox.y1 + d < a.bbox.y0
        )

    def _opening_borders_room(self, opening: Node, room: Node) -> bool:
        d = self.adjacency_dilation
        ocx, ocy = opening.centroid
        return (
            room.bbox.x0 - d <= ocx <= room.bbox.x1 + d
            and room.bbox.y0 - d <= ocy <= room.bbox.y1 + d
        )
