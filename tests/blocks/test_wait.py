import threading
import time

import pytest

from flow.blocks.base import BlockEnv
from flow.blocks.wait import WaitBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import MonitorInfo, Node
from flow.platform.fake import FakeCapture
from flow.regions.model import Region
from tests.helpers import render_text


def make(frame, stop=None, interval=5, timeout=300):
    env = BlockEnv(
        FakeCapture(frame, MonitorInfo("m", 0, 0, 400, 80)),
        None,
        {"r1": Region("r1", "box", 0, 0, 400, 80)},
        stop_flag=stop or threading.Event(),
    )
    cfg = {
        "region": "r1",
        "mode": "contains",
        "pattern": "DIAMOND",
        "interval_ms": interval,
        "timeout_ms": timeout,
        "case_sensitive": False,
    }
    return env, Node("n", "wait", 0, 0, cfg, ["matched", "timeout", "error"])


def test_match_returns_matched():
    env, node = make(render_text("DIAMOND 3"))
    ctx = ExecutionContext()
    assert WaitBlock().run(node, ctx, env) == "matched"
    assert "DIAMOND" in ctx.text.upper()


def test_empty_ocr_returns_timeout():
    env, node = make(render_text(""))
    assert WaitBlock().run(node, ExecutionContext(), env) == "timeout"


def test_wait_logs_each_capture_and_text():
    env, node = make(render_text("DIAMOND 3"))
    logs: list[str] = []
    env.log = logs.append
    WaitBlock().run(node, ExecutionContext(), env)
    assert any("DIAMOND" in line and "400x80" in line for line in logs)


def test_wait_logs_timeout():
    env, node = make(render_text(""))
    node.config["timeout_ms"] = 20
    logs: list[str] = []
    env.log = logs.append
    assert WaitBlock().run(node, ExecutionContext(), env) == "timeout"
    assert any("timeout after" in line for line in logs)


def test_regex_sets_matches():
    env, node = make(render_text("PRICE 500"))
    node.config.update(mode="regex", pattern=r"PRICE (\d+)")
    ctx = ExecutionContext()
    assert WaitBlock().run(node, ctx, env) == "matched"
    assert ctx.matches == ["500"]


def test_stop_interrupts_wait():
    stop = threading.Event()
    env, node = make(render_text(""), stop=stop, interval=20, timeout=60000)
    stop.set()
    try:
        WaitBlock().run(node, ExecutionContext(), env)
        assert False, "expected RunStopped"
    except RunStopped:
        pass


def test_stop_wakes_long_interval():
    stop = threading.Event()
    env, node = make(render_text(""), stop=stop, interval=5000, timeout=60000)

    def stopper():
        time.sleep(0.05)
        stop.set()

    threading.Thread(target=stopper).start()
    started = time.monotonic()
    with pytest.raises(RunStopped):
        WaitBlock().run(node, ExecutionContext(), env)
    assert time.monotonic() - started < 1.0
