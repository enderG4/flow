import pytest

from flow.blocks.decide import DecideBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError
from flow.engine.graph import Node


def node(code, ports=("accept", "other", "error")):
    return Node("d", "decide", 0, 0, {"code": code}, list(ports))


def test_routes_on_text():
    n = node("def decide(ctx):\n    return 'accept' if 'diamond' in ctx.text.lower() else 'other'")
    assert DecideBlock().run(n, ExecutionContext(text="DIAMOND"), None) == "accept"
    assert DecideBlock().run(n, ExecutionContext(text="dirt"), None) == "other"


def test_unknown_return_raises_block_error():
    n = node("def decide(ctx):\n    return 'nope'")
    with pytest.raises(BlockError):
        DecideBlock().run(n, ExecutionContext(), None)


def test_exception_raises_block_error():
    n = node("def decide(ctx):\n    raise ValueError('x')")
    with pytest.raises(BlockError):
        DecideBlock().run(n, ExecutionContext(), None)


def test_vars_persist_across_calls():
    n = node("def decide(ctx):\n    ctx.vars['n'] = ctx.vars.get('n', 0) + 1\n    return 'other'")
    ctx = ExecutionContext()
    DecideBlock().run(n, ctx, None)
    DecideBlock().run(n, ctx, None)
    assert ctx.vars["n"] == 2
