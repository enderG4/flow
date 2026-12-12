import threading

import pytest

from flow.blocks.base import BlockEnv
from flow.blocks.click import ClickBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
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


def test_click_logs_action():
    logs: list[str] = []
    ClickBlock().run(node({}), ExecutionContext(), BlockEnv(None, RecordingInput(), {}, log=logs.append))
    assert logs == ["click 100,200 left"]


def test_dry_run_logs_without_clicking():
    logs: list[str] = []
    inp = RecordingInput()
    ClickBlock().run(node({}), ExecutionContext(), BlockEnv(None, inp, {}, dry_run=True, log=logs.append))
    assert logs == ["dry-run click 100,200 left"]
    assert inp.events == []


def test_stop_interrupts_post_delay():
    stop = threading.Event()
    stop.set()
    env = BlockEnv(None, RecordingInput(), {}, stop_flag=stop)
    with pytest.raises(RunStopped):
        ClickBlock().run(node({"post_delay_ms": 5000}), ExecutionContext(), env)
