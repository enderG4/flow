import json
from pathlib import Path

from flow.engine.errors import ConfigError
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.regions.model import Region


def flow_to_dict(flow: Flow) -> dict:
    return {
        "version": flow.version,
        "name": flow.name,
        "canvas": flow.canvas,
        "monitor": flow.monitor.to_dict(),
        "regions": [r.to_dict() for r in flow.regions.values()],
        "nodes": [
            {"id": n.id, "type": n.type, "x": n.x, "y": n.y, "config": n.config, "ports": n.ports}
            for n in flow.nodes.values()
        ],
        "edges": [
            {"from": e.from_node, "port": e.port, "to": e.to_node} for e in flow.edges
        ],
    }


def flow_from_dict(d: dict) -> Flow:
    if d.get("version") != 1:
        raise ConfigError(f"unsupported flow version {d.get('version')!r}")
    regions = {r["id"]: Region.from_dict(r) for r in d.get("regions", [])}
    nodes = {
        n["id"]: Node(n["id"], n["type"], n["x"], n["y"], n.get("config", {}), n.get("ports", []))
        for n in d.get("nodes", [])
    }
    edges = [Edge(e["from"], e["port"], e["to"]) for e in d.get("edges", [])]
    return Flow(
        d["version"],
        d.get("name", "flow"),
        MonitorInfo.from_dict(d["monitor"]),
        regions,
        nodes,
        edges,
        d.get("canvas", {"pan": [0.0, 0.0], "zoom": 1.0}),
    )


def save_flow(flow: Flow, path: Path) -> None:
    Path(path).write_text(json.dumps(flow_to_dict(flow), indent=2))


def load_flow(path: Path, current_monitor: MonitorInfo | None = None) -> tuple[Flow, list[str]]:
    flow = flow_from_dict(json.loads(Path(path).read_text()))
    warnings: list[str] = []
    if current_monitor is not None:
        m = flow.monitor
        if (m.width, m.height) != (current_monitor.width, current_monitor.height):
            warnings.append(
                f"flow authored on {m.width}x{m.height}, current monitor is "
                f"{current_monitor.width}x{current_monitor.height}; coordinates may be stale"
            )
    return flow, warnings
