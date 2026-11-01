from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGraphicsScene

from flow.app.canvas.edge_item import EdgeItem
from flow.app.canvas.node_item import NodeItem
from flow.engine.graph import Edge, Flow, MonitorInfo, Node

def find_port_at(scene: "CanvasScene", pos, radius: float = 9.0):
    for item in scene.node_items.values():
        for port in item.ports:
            anchor = item.port_anchor(port)
            if (anchor.x() - pos.x()) ** 2 + (anchor.y() - pos.y()) ** 2 <= radius * radius:
                return item, port
    return None


DEFAULT_PORTS = {
    "start": ["out", "error"],
    "read_text": ["out", "error"],
    "wait": ["matched", "timeout", "error"],
    "decide": ["accept", "other", "error"],
    "click": ["out", "error"],
    "exit": [],
}


class CanvasScene(QGraphicsScene):
    def __init__(self) -> None:
        super().__init__()
        self.node_items: dict[str, NodeItem] = {}
        self.edge_items: list[EdgeItem] = []
        self._counter = 0

    def add_block(self, type: str, x: float, y: float, ports: list[str] | None = None) -> NodeItem:
        self._counter += 1
        node_id = f"n{self._counter}"
        node = NodeItem(node_id, type, list(ports) if ports is not None else DEFAULT_PORTS.get(type, ["out", "error"]))
        node.setPos(x, y)
        self.addItem(node)
        self.node_items[node_id] = node
        return node

    def connect_nodes(self, src: NodeItem, port: str, dst: NodeItem) -> EdgeItem | None:
        if port not in src.ports:
            return None
        edge = EdgeItem(src, port, dst)
        self.addItem(edge)
        self.edge_items.append(edge)
        src.edges.append(edge)
        dst.edges.append(edge)
        return edge

    def set_node_error(self, node_id: str, has_error: bool) -> None:
        item = self.node_items.get(node_id)
        if item is not None:
            item.error = has_error
            item.update()

    def clear_errors(self) -> None:
        for item in self.node_items.values():
            item.error = False
            item.update()

    def remove_node(self, node: NodeItem) -> None:
        for edge in list(node.edges):
            self.removeItem(edge)
            if edge in self.edge_items:
                self.edge_items.remove(edge)
            for other in (edge.src, edge.dst):
                if edge in other.edges:
                    other.edges.remove(edge)
        self.removeItem(node)
        self.node_items.pop(node.node_id, None)

    def to_flow(self, name: str, monitor: MonitorInfo, regions: dict) -> Flow:
        nodes: dict[str, Node] = {}
        for node_id, item in self.node_items.items():
            nodes[node_id] = Node(node_id, item.type, item.pos().x(), item.pos().y(), dict(item.config), list(item.ports))
        edges = [Edge(e.src.node_id, e.port, e.dst.node_id) for e in self.edge_items]
        return Flow(1, name, monitor, dict(regions), nodes, edges, {"pan": [0.0, 0.0], "zoom": 1.0})

    def set_flow(self, flow: Flow) -> None:
        self.clear()
        self.node_items.clear()
        self.edge_items.clear()
        self._counter = 0
        for node in flow.nodes.values():
            item = NodeItem(node.id, node.type, list(node.ports))
            item.config = dict(node.config)
            item.setPos(node.x, node.y)
            self.addItem(item)
            self.node_items[node.id] = item
            try:
                self._counter = max(self._counter, int(node.id.lstrip("n") or 0))
            except ValueError:
                pass
        for edge in flow.edges:
            src = self.node_items.get(edge.from_node)
            dst = self.node_items.get(edge.to_node)
            if src and dst:
                self.connect_nodes(src, edge.port, dst)
