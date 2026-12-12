import threading

from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.errors import BlockError, RunStopped
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.engine.scheduler import Scheduler


class Start(BlockSpec):
    type, label, description = "start", "Start", ""

    def run(self, node, ctx, env):
        return "out"


class Out(BlockSpec):
    type, label, description = "out", "Out", ""

    def run(self, node, ctx, env):
        return "out"


class Boom(BlockSpec):
    type, label, description = "boom", "Boom", ""

    def run(self, node, ctx, env):
        raise BlockError("kaboom")


class Stop(BlockSpec):
    type, label, description = "stop", "Stop", ""

    def run(self, node, ctx, env):
        raise RunStopped()


class Exit(BlockSpec):
    type, label, description = "exit", "Exit", ""

    def ports(self, node):
        return []

    def run(self, node, ctx, env):
        return None


def build(types, edges, **kw):
    nodes = {f"n{i}": Node(f"n{i}", t, 0, 0, {}, ["out", "error"]) for i, t in enumerate(types)}
    reg = BlockRegistry()
    for spec in (Start(), Out(), Boom(), Stop(), Exit()):
        reg.register(spec)
    flow = Flow(1, "t", MonitorInfo("m", 0, 0, 100, 100), {}, nodes, edges)
    env = BlockEnv(None, None, {}, stop_flag=kw.get("stop_flag", threading.Event()))
    return flow, reg, env


def test_linear_run_exits():
    flow, reg, env = build(
        ["start", "out"], [Edge("n0", "out", "n1"), Edge("n1", "out", "n1")]
    )
    flow.nodes["n1"].type = "exit"
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"


def test_error_without_error_wire_stops():
    flow, reg, env = build(["start", "boom"], [Edge("n0", "out", "n1")])
    res = Scheduler(flow, reg, env).run()
    assert res.status == "error" and "kaboom" in res.error


def test_error_with_error_wire_continues():
    flow, reg, env = build(
        ["start", "boom", "exit"],
        [Edge("n0", "out", "n1"), Edge("n1", "error", "n2")],
    )
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"


def test_stop_flag_wins():
    flow, reg, env = build(["start", "out"], [])
    env.stop_flag.set()
    res = Scheduler(flow, reg, env).run()
    assert res.status == "stopped"


def test_unknown_port_is_error():
    flow, reg, env = build(["start", "out"], [Edge("n0", "out", "n1")])
    flow.nodes["n1"].ports = ["other"]
    res = Scheduler(flow, reg, env).run()
    assert res.status == "error" and "out" in res.error


def test_step_limit():
    flow, reg, env = build(
        ["start", "out"], [Edge("n0", "out", "n1"), Edge("n1", "out", "n1")]
    )
    res = Scheduler(flow, reg, env, max_steps=5).run()
    assert res.status == "step_limit" and res.steps == 5


def test_emits_active_before_each_step():
    flow, reg, env = build(["start", "exit"], [Edge("n0", "out", "n1")])
    events = []
    res = Scheduler(flow, reg, env, on_event=lambda e, d: events.append((e, d))).run()
    assert res.status == "exited"
    assert events[0][0] == "active" and events[0][1]["node_id"] == "n0"
    assert any(e == "active" and d["node_id"] == "n1" for e, d in events)
