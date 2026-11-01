from flow.blocks.base import BlockEnv
from flow.blocks.exit import ExitBlock
from flow.blocks.start import StartBlock
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.runtime.run_controller import RunController


def test_controller_emits_finished(qapp):
    reg = BlockRegistry()
    reg.register(StartBlock())
    reg.register(ExitBlock())
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    flow = Flow(1, "t", MonitorInfo("m", 0, 0, 10, 10), {}, nodes, [Edge("s", "out", "e")])
    results = []
    c = RunController()
    c.finished.connect(results.append)
    c.start(flow, reg, BlockEnv(None, None, {}))
    c.wait(2000)
    assert results and results[0].status == "exited"
