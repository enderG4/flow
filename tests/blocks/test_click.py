from flow.blocks.base import BlockEnv
from flow.blocks.click import ClickBlock
from flow.engine.context import ExecutionContext
from flow.engine.graph import Node
from flow.platform.fake import RecordingInput


def node(cfg):
    base = {"x": 100, "y": 200, "button": "left", "move_duration_ms": 0, "post_delay_ms": 0}
    base.update(cfg)
    return Node("c", "click", 0, 0, base, ["out", "error"])


def test_click_emits_move_then_click():
    inp = RecordingInput()
    ClickBlock().run(node({}), ExecutionContext(), BlockEnv(None, inp, {}))
    assert inp.events == [("move", 100, 200, ""), ("click", 100, 200, "left")]


def test_dry_run_emits_no_input():
    inp = RecordingInput()
    ClickBlock().run(node({}), ExecutionContext(), BlockEnv(None, inp, {}, dry_run=True))
    assert inp.events == []
