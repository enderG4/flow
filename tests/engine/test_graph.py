import pytest

from flow.engine.errors import ConfigError
from flow.engine.graph import Edge, Flow, MonitorInfo, Node


def make_flow() -> Flow:
    m = MonitorInfo("DP-2", 0, 0, 1920, 1080)
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    edges = [Edge("s", "out", "e")]
    return Flow(1, "t", m, {}, nodes, edges)


def test_start_and_next():
    f = make_flow()
    assert f.start_node().id == "s"
    assert f.next_node("s", "out").id == "e"
    assert f.next_node("s", "nope") is None


def test_validate_catches_bad_port_and_bad_target():
    f = make_flow()
    f.edges = [Edge("s", "missing", "ghost")]
    errs = f.validate()
    assert any("missing" in e for e in errs) and any("ghost" in e for e in errs)


def test_start_node_requires_exactly_one():
    f = make_flow()
    f.nodes["s2"] = Node("s2", "start", 0, 0, {}, ["out", "error"])
    with pytest.raises(ConfigError):
        f.start_node()
