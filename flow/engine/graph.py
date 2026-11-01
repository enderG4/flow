from dataclasses import dataclass, field
from typing import Any

from flow.engine.errors import ConfigError
from flow.regions.model import Region


@dataclass(frozen=True)
class MonitorInfo:
    name: str
    x: int
    y: int
    width: int
    height: int

    def to_dict(self) -> dict:
        return {"name": self.name, "x": self.x, "y": self.y, "width": self.width, "height": self.height}

    @staticmethod
    def from_dict(d: dict) -> "MonitorInfo":
        return MonitorInfo(d["name"], int(d["x"]), int(d["y"]), int(d["width"]), int(d["height"]))


@dataclass
class Node:
    id: str
    type: str
    x: float
    y: float
    config: dict[str, Any]
    ports: list[str]


@dataclass(frozen=True)
class Edge:
    from_node: str
    port: str
    to_node: str


@dataclass
class Flow:
    version: int
    name: str
    monitor: MonitorInfo
    regions: dict[str, Region]
    nodes: dict[str, Node]
    edges: list[Edge]
    canvas: dict[str, Any] = field(default_factory=lambda: {"pan": [0.0, 0.0], "zoom": 1.0})

    def start_node(self) -> Node:
        starts = [n for n in self.nodes.values() if n.type == "start"]
        if len(starts) != 1:
            raise ConfigError(f"flow must contain exactly one start node, found {len(starts)}")
        return starts[0]

    def outgoing(self, node_id: str, port: str) -> Edge | None:
        for edge in self.edges:
            if edge.from_node == node_id and edge.port == port:
                return edge
        return None

    def next_node(self, node_id: str, port: str) -> Node | None:
        edge = self.outgoing(node_id, port)
        return self.nodes.get(edge.to_node) if edge else None

    def validate(self) -> list[str]:
        errors: list[str] = []
        starts = [n for n in self.nodes.values() if n.type == "start"]
        if len(starts) != 1:
            errors.append(f"flow needs exactly one start node, found {len(starts)}")
        for edge in self.edges:
            src = self.nodes.get(edge.from_node)
            if src is None:
                errors.append(f"edge from unknown node {edge.from_node!r}")
                continue
            if edge.to_node not in self.nodes:
                errors.append(f"edge targets unknown node {edge.to_node!r}")
            if edge.port not in src.ports:
                errors.append(f"node {src.id!r} has no port {edge.port!r}")
        return errors
