from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGraphicsScene

from flow.app.canvas.edge_item import EdgeItem
from flow.app.canvas.node_item import PORT_H, WIDTH, NodeItem
from flow.engine.graph import Edge, Flow, MonitorInfo, Node


def find_port_at(scene: "CanvasScene", pos, radius: float = 14.0):
    best = None
    best_distance = radius * radius
    for item in scene.node_items.values():
        for port in item.ports:
            anchor = item.port_anchor(port)
            distance = (anchor.x() - pos.x()) ** 2 + (anchor.y() - pos.y()) ** 2
            if distance <= best_distance:
                best_distance = distance
                best = (item, port)
    if best is not None:
        return best

    for item in reversed(list(scene.node_items.values())):
        local = item.mapFromScene(pos)
        if not (0 <= local.x() <= WIDTH and 0 <= local.y() <= item.height):
            continue
        if local.x() >= WIDTH - 54:
            for index, port in enumerate(item.ports):
                if abs(local.y() - item.port_y(index)) <= PORT_H / 2 + 2:
                    return item, port
    return None


DEFAULT_PORTS = {
    "start": ["out", "error"],
    "read_text": ["out", "error"],
    "wait": ["matched", "timeout", "error"],
    "sleep": ["out", "error"],
    "decide": ["accept", "other", "error"],
    "decide_image": ["accept", "other", "error"],
    "click": ["out", "error"],
    "key": ["out", "error"],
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
        for existing in list(src.edges):
            if existing.src is src and existing.port == port:
                self.remove_edge(existing)
        edge = EdgeItem(src, port, dst)
        self.addItem(edge)
        self.edge_items.append(edge)
        src.edges.append(edge)
        dst.edges.append(edge)
        incoming = [item for item in dst.edges if item.dst is dst]
        for index, item in enumerate(incoming):
            item._lane = index
            item.update_path()
        src.update()
        dst.update()
        return edge

    def remove_edge(self, edge: EdgeItem) -> None:
        if edge in self.edge_items:
            self.edge_items.remove(edge)
        for node in (edge.src, edge.dst):
            if edge in node.edges:
                node.edges.remove(edge)
            node.update()
        self.removeItem(edge)
        incoming = [item for item in edge.dst.edges if item.dst is edge.dst]
        for index, item in enumerate(incoming):
            item._lane = index
            item.update_path()

    def set_node_error(self, node_id: str, has_error: bool) -> None:
        item = self.node_items.get(node_id)
        if item is not None:
            item.error = has_error
            item.update()

    def set_active_node(self, node_id: str | None) -> None:
        for item in self.node_items.values():
            active = item.node_id == node_id
            if item.active != active:
                item.active = active
                item.update()

    def clear_errors(self) -> None:
        for item in self.node_items.values():
            item.error = False
            item.update()

    def remove_node(self, node: NodeItem) -> None:
        for edge in list(node.edges):
            self.remove_edge(edge)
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


    def auto_arrange(self) -> None:
        if not self.node_items:
            return
        start = next((node for node in self.node_items.values() if node.type == "start"), None)
        roots = [start] if start is not None else list(self.node_items.values())[:1]
        depth: dict[str, int] = {}
        queue = []
        for node in roots:
            depth[node.node_id] = 0
            queue.append(node)
        while queue:
            node = queue.pop(0)
            for edge in self.edge_items:
                if edge.src is node and edge.dst.node_id not in depth:
                    depth[edge.dst.node_id] = depth[node.node_id] + 1
                    queue.append(edge.dst)

        next_depth = max(depth.values(), default=-1) + 1
        for node in self.node_items.values():
            if node.node_id not in depth:
                depth[node.node_id] = next_depth
                next_depth += 1

        columns: dict[int, list] = {}
        for node in self.node_items.values():
            columns.setdefault(depth[node.node_id], []).append(node)

        x_gap = 260
        y_gap = 140
        for column, nodes in columns.items():
            nodes.sort(key=lambda item: (item.pos().y(), item.node_id))
            for row, node in enumerate(nodes):
                node.setPos(40 + column * x_gap, 40 + row * y_gap)

        for edge in self.edge_items:
            edge.update_path()
