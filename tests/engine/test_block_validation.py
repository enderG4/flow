from flow.blocks.base import BlockEnv
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.start import StartBlock
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.engine.scheduler import Scheduler
from flow.platform.fake import FakeCapture
from tests.helpers import render_text


def test_missing_region_fails_before_running():
    reg = BlockRegistry()
    reg.register(StartBlock())
    reg.register(ReadTextBlock())
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "r": Node("r", "read_text", 0, 0, {"region": "nope", "preset": "auto"}, ["out", "error"]),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    edges = [Edge("s", "out", "r"), Edge("r", "out", "e")]
    m = MonitorInfo("m", 0, 0, 400, 80)
    flow = Flow(1, "t", m, {}, nodes, edges)
    env = BlockEnv(FakeCapture(render_text("X"), m), None, {})
    res = Scheduler(flow, reg, env).run()
    assert res.status == "error" and res.steps == 0 and "nope" in res.error
