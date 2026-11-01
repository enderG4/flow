from flow.app.canvas.scene import CanvasScene
from flow.engine.graph import MonitorInfo


def test_add_connect_and_serialize(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    b = scene.add_block("exit", 200, 0)
    scene.connect_nodes(a, "out", b)
    flow = scene.to_flow("t", MonitorInfo("m", 0, 0, 100, 100), {})
    assert flow.nodes[a.node_id].type == "start"
    assert len(flow.edges) == 1 and flow.edges[0].port == "out"
