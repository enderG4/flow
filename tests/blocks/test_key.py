import threading

import pytest

from flow.blocks.base import BlockEnv
from flow.blocks.key import KeyBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import Node
from flow.platform.fake import RecordingInput


def node(**cfg):
    base = {"key": "w", "times": 1, "hold_ms": 0, "interval_ms": 0}
    base.update(cfg)
    return Node("k", "key", 0, 0, base, ["out", "error"])


class FakeStop:
    def __init__(self) -> None:
        self.waits: list[int] = []
        self.flag = False

    def is_set(self) -> bool:
        return self.flag

    def set(self) -> None:
        self.flag = True

    def clear(self) -> None:
        self.flag = False

    def wait(self, seconds: float) -> bool:
        self.waits.append(round(seconds * 1000))
        return self.flag


def test_presses_key_requested_times():
    inp = RecordingInput()
    KeyBlock().run(node(times=3), ExecutionContext(), BlockEnv(None, inp, {}))
    assert inp.events == [("key_down", 0, 0, "w"), ("key_up", 0, 0, "w")] * 3


def test_holds_each_press_and_waits_between():
    stop = FakeStop()
    inp = RecordingInput()
    KeyBlock().run(
        node(times=2, hold_ms=120, interval_ms=80),
        ExecutionContext(),
        BlockEnv(None, inp, {}, stop_flag=stop),
    )
    assert stop.waits == [120, 80, 120]


def test_dry_run_emits_no_input():
    inp = RecordingInput()
    logs: list[str] = []
    KeyBlock().run(
        node(times=2),
        ExecutionContext(),
        BlockEnv(None, inp, {}, dry_run=True, log=logs.append),
    )
    assert inp.events == []
    assert logs == ["dry-run key 'w' x2 hold=0ms interval=0ms"]


def test_logs_key_action():
    logs: list[str] = []
    KeyBlock().run(node(times=2), ExecutionContext(), BlockEnv(None, RecordingInput(), {}, log=logs.append))
    assert logs == ["key 'w' x2 hold=0ms interval=0ms"]


def test_stop_before_start_presses_nothing():
    stop = threading.Event()
    stop.set()
    inp = RecordingInput()
    with pytest.raises(RunStopped):
        KeyBlock().run(node(times=3), ExecutionContext(), BlockEnv(None, inp, {}, stop_flag=stop))
    assert inp.events == []


def test_stop_during_hold_releases_key():
    stop = threading.Event()

    class StopOnDown(RecordingInput):
        def key_down(self, name: str) -> None:
            super().key_down(name)
            stop.set()

    inp = StopOnDown()
    with pytest.raises(RunStopped):
        KeyBlock().run(
            node(hold_ms=5000),
            ExecutionContext(),
            BlockEnv(None, inp, {}, stop_flag=stop),
        )
    assert inp.events == [("key_down", 0, 0, "w"), ("key_up", 0, 0, "w")]


def test_validate_rejects_empty_key():
    env = BlockEnv(None, None, {})
    errors = KeyBlock().validate(node(key="  "), env)
    assert any("key is required" in message for message in errors)


def test_validate_rejects_key_names_with_spaces():
    env = BlockEnv(None, None, {})
    errors = KeyBlock().validate(node(key="left shift"), env)
    assert any("single key name" in message for message in errors)


def test_validate_rejects_unsupported_keys():
    env = BlockEnv(None, None, {})
    errors = KeyBlock().validate(node(key="f13"), env)
    assert any("unsupported" in message for message in errors)


def test_validate_accepts_key_aliases():
    env = BlockEnv(None, None, {})
    assert KeyBlock().validate(node(key="shift"), env) == []


def test_validate_rejects_bad_counts_or_durations():
    env = BlockEnv(None, None, {})
    assert KeyBlock().validate(node(times=0), env)
    assert KeyBlock().validate(node(hold_ms=-1), env)
    assert KeyBlock().validate(node(interval_ms=-1), env)
    assert KeyBlock().validate(node(times=1, hold_ms=50, interval_ms=50), env) == []
