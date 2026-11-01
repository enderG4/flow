from flow.blocks.exit import ExitBlock
from flow.blocks.start import StartBlock
from flow.engine.context import ExecutionContext
from flow.engine.graph import Node


def test_start_returns_out_and_exit_returns_none():
    ctx = ExecutionContext()
    s = Node("s", "start", 0, 0, {}, ["out", "error"])
    e = Node("e", "exit", 0, 0, {}, [])
    assert StartBlock().run(s, ctx, None) == "out"
    assert ExitBlock().run(e, ctx, None) is None
    assert ExitBlock().ports(e) == []
