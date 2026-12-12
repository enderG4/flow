import threading

import pytest

from flow.blocks.base import BlockEnv
from flow.blocks.sleep import SleepBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import Node


def node(cfg):
    return Node("s", "sleep", 0, 0, cfg, ["out", "error"])


def test_sleep_returns_out():
    env = BlockEnv(None, None, {})
    assert SleepBlock().run(node({"duration_ms": 1}), ExecutionContext(), env) == "out"


def test_sleep_stops_promptly():
    stop = threading.Event()
    stop.set()
    env = BlockEnv(None, None, {}, stop_flag=stop)
    with pytest.raises(RunStopped):
        SleepBlock().run(node({"duration_ms": 5000}), ExecutionContext(), env)


def test_sleep_logs():
    logs: list[str] = []
    env = BlockEnv(None, None, {}, log=logs.append)
    SleepBlock().run(node({"duration_ms": 0}), ExecutionContext(), env)
    assert logs == ["sleep 0ms"]


def test_sleep_validate_rejects_negative():
    env = BlockEnv(None, None, {})
    assert SleepBlock().validate(node({"duration_ms": -1}), env)
