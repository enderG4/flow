from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from flow.app import theme
from flow.app.canvas.scene import CanvasScene, find_port_at
from flow.app.canvas.view import CanvasView
from flow.engine.graph import MonitorInfo


def test_add_connect_and_serialize(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 200, 0)
    scene.connect_nodes(a, "out", b)
    flow = scene.to_flow("t", MonitorInfo("m", 0, 0, 100, 100), {})
    assert flow.nodes[a.node_id].type == "start"
    assert len(flow.edges) == 1 and flow.edges[0].port == "out"


def test_node_labels_and_edge_label(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 300, 0)
    edge = scene.connect_nodes(a, "out", b)
    assert a.label == "Start" and b.label == "Exit"
    assert edge.label == "out"
    end = edge.path().pointAtPercent(1.0)
    anchor = b.input_anchor()
    assert abs(end.x() - anchor.x()) < 0.01 and abs(end.y() - anchor.y()) < 0.01


def test_node_summary_reflects_config(qapp):
    scene = CanvasScene()
    node = scene.add_block("click", 0, 0)
    node.config = {"x": 111, "y": 222, "button": "right"}
    assert "111,222" in node.summary()


def test_new_block_default_ports(qapp):
    scene = CanvasScene()
    assert scene.add_block("key", 0, 0).ports == ["out", "error"]
    assert scene.add_block("decide_image", 0, 0).ports == ["accept", "other", "error"]


def test_node_item_has_type_icon(qapp):
    scene = CanvasScene()
    node = scene.add_block("key", 0, 0)
    assert not node.icon_pixmap.isNull()


def test_connect_replaces_same_port_edge(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 200, 0)
    c = scene.add_block("exit", 400, 0)
    scene.connect_nodes(a, "out", b)
    scene.connect_nodes(a, "out", c)
    assert len(scene.edge_items) == 1
    assert scene.edge_items[0].dst is c


def test_remove_edge(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 200, 0)
    edge = scene.connect_nodes(a, "out", b)
    scene.remove_edge(edge)
    assert scene.edge_items == []
    assert edge not in a.edges and edge not in b.edges


def test_port_drag_creates_labelled_preview(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 60, 60)
    view = CanvasView(scene)
    view.resize(500, 400)
    view.show()
    qapp.processEvents()
    pos = view.mapFromScene(a.port_anchor("out"))
    QTest.mousePress(view.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    assert view._wire_from == (a, "out")
    assert view._temp is not None and view._temp.scene() is scene
    assert view._temp.pen().color().name() == theme.ACCENT.lower()
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    assert view._temp is None


def test_drop_on_input_socket_connects(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 60, 60)
    b = scene.add_block("wait", 420, 60)
    view = CanvasView(scene)
    view.resize(800, 400)
    view.show()
    qapp.processEvents()
    start = view.mapFromScene(a.port_anchor("out"))
    end = view.mapFromScene(b.input_anchor())
    QTest.mousePress(view.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(view.viewport(), end)
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.NoModifier, end)
    assert len(scene.edge_items) == 1
    assert scene.edge_items[0].dst is b


def test_port_label_row_starts_wire(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 60, 60)
    hit = find_port_at(scene, a.mapToScene(a.width() - 30, a.port_y(0)))
    assert hit == (a, "out")


def test_port_hit_does_not_leak_across_nodes(qapp):
    scene = CanvasScene()
    start = scene.add_block("start", 60, 60)
    wait = scene.add_block("wait", 420, 60)
    target = wait.mapToScene(wait.width() - 30, wait.port_y(0))
    assert find_port_at(scene, target) == (wait, "matched")
    assert find_port_at(scene, target) != (start, "out")


def test_middle_drag_pans_view(qapp):
    scene = CanvasScene()
    scene.add_block("start", 0, 0)
    view = CanvasView(scene)
    view.setSceneRect(-1000, -1000, 2000, 2000)
    view.resize(400, 300)
    view.show()
    qapp.processEvents()
    before = view.horizontalScrollBar().value()
    QTest.mousePress(view.viewport(), Qt.MiddleButton, Qt.NoModifier, QPoint(220, 150))
    QTest.mouseMove(view.viewport(), QPoint(140, 150))
    assert view.horizontalScrollBar().value() == before + 80
    QTest.mouseRelease(view.viewport(), Qt.MiddleButton, Qt.NoModifier, QPoint(140, 150))
    assert view._panning is False


def test_edge_is_orthogonal_and_labeled(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 500, 120)
    edge = scene.connect_nodes(a, "out", b)
    path = edge.path()
    assert path.elementCount() >= 4
    end = path.pointAtPercent(1.0)
    anchor = b.input_anchor()
    assert abs(end.x() - anchor.x()) < 0.01 and abs(end.y() - anchor.y()) < 0.01
    assert edge.label == "out"


def test_auto_arrange_columns(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 500)
    b = scene.add_block("wait", 500, 0)
    c = scene.add_block("exit", 0, 0)
    scene.connect_nodes(a, "out", b)
    scene.connect_nodes(b, "matched", c)
    scene.auto_arrange()
    assert a.pos().x() < b.pos().x() < c.pos().x()
    positions = {(n.pos().x(), n.pos().y()) for n in (a, b, c)}
    assert len(positions) == 3


def test_focus_beyond_last_adds_camera_space(qapp):
    scene = CanvasScene()
    scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 400, 0)
    view = CanvasView(scene)
    view.resize(400, 300)
    view.show()
    view.focus_beyond_last()
    assert view.sceneRect().right() > b.sceneBoundingRect().right()
