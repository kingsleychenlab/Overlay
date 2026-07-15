from overlay.graph import BBox, Edge, ElementGraph, Node


def test_bbox_normalizes_and_measures():
    b = BBox(10, 20, 4, 6)  # corners out of order
    assert b.x0 == 4 and b.y0 == 6 and b.x1 == 10 and b.y1 == 20
    assert b.width == 6 and b.height == 14
    assert b.centroid == (7.0, 13.0)


def test_bbox_iou():
    a = BBox(0, 0, 10, 10)
    assert a.iou(BBox(0, 0, 10, 10)) == 1.0
    assert a.iou(BBox(20, 20, 30, 30)) == 0.0
    # Half-overlap in x, full in y -> inter 50, union 150.
    assert abs(a.iou(BBox(5, 0, 15, 10)) - (50 / 150)) < 1e-9


def test_graph_json_roundtrip():
    g = ElementGraph(meta={"detector": "x"})
    g.add_node(Node("room_0", "room", BBox(0, 0, 10, 10), attributes={"label": "Bath"}))
    g.add_node(Node("door_0", "door", BBox(9, 4, 11, 6)))
    g.add_edge(Edge("door_0", "room_0", "connects"))

    restored = ElementGraph.from_dict(g.to_dict())
    assert len(restored) == 2
    assert restored.node_by_id("room_0").attributes["label"] == "Bath"
    assert restored.edges[0].relation == "connects"
    assert restored.types() == {"room", "door"}
