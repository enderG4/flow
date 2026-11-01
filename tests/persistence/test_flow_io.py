from pathlib import Path

from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.persistence.flow_io import load_flow, save_flow
from flow.regions.model import Region


def sample() -> Flow:
    m = MonitorInfo("DP-2", 0, 0, 1920, 1080)
    nodes = {"s": Node("s", "start", 0.0, 0.0, {}, ["out", "error"])}
    return Flow(
        1,
        "demo",
        m,
        {"r1": Region("r1", "box", 1, 2, 3, 4)},
        nodes,
        [Edge("s", "out", "s")],
        {"pan": [0.0, 0.0], "zoom": 1.0},
    )


def test_round_trip(tmp_path: Path):
    p = tmp_path / "f.json"
    save_flow(sample(), p)
    flow, warns = load_flow(p)
    assert flow == sample() and warns == []


def test_monitor_size_mismatch_warns(tmp_path: Path):
    p = tmp_path / "f.json"
    save_flow(sample(), p)
    flow, warns = load_flow(p, MonitorInfo("X", 0, 0, 2560, 1440))
    assert flow.name == "demo" and len(warns) == 1 and "1920x1080" in warns[0]
