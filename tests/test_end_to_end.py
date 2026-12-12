import threading

import numpy as np

from flow.blocks.base import BlockEnv
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.decide_image import DecideImageBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.key import KeyBlock
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.start import StartBlock
from flow.blocks.wait import WaitBlock
from flow.engine.graph import Edge, Flow, MonitorInfo, Node
from flow.engine.registry import BlockRegistry
from flow.engine.scheduler import Scheduler
from flow.platform.fake import FakeCapture, RecordingInput
from flow.regions.model import Region
from tests.helpers import render_text


def test_read_decide_click_exit():
    frame = render_text("DIAMOND 3")
    m = MonitorInfo("m", 0, 0, 400, 80)
    reg = BlockRegistry()
    for b in (StartBlock(), ReadTextBlock(), DecideBlock(), ClickBlock(), ExitBlock(), WaitBlock()):
        reg.register(b)
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "r": Node("r", "read_text", 0, 0, {"region": "r1", "preset": "single-line"}, ["out", "error"]),
        "d": Node(
            "d",
            "decide",
            0,
            0,
            {"code": "def decide(ctx):\n    return 'accept' if 'DIAMOND' in ctx.text.upper() else 'error'"},
            ["accept", "error"],
        ),
        "c": Node(
            "c",
            "click",
            0,
            0,
            {"x": 10, "y": 20, "button": "left", "move_duration_ms": 0, "post_delay_ms": 0},
            ["out", "error"],
        ),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    edges = [Edge("s", "out", "r"), Edge("r", "out", "d"), Edge("d", "accept", "c"), Edge("c", "out", "e")]
    flow = Flow(1, "e2e", m, {"r1": Region("r1", "box", 0, 0, 400, 80)}, nodes, edges)
    inp = RecordingInput()
    env = BlockEnv(FakeCapture(frame, m), inp, flow.regions, stop_flag=threading.Event())
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"
    assert inp.events == [("move", 10, 20, ""), ("click", 10, 20, "left")]


def test_image_decide_drives_key_presses():
    frame = np.zeros((40, 80, 3), dtype=np.uint8)
    frame[10:20, 60:70] = 255
    m = MonitorInfo("m", 0, 0, 80, 40)
    reg = BlockRegistry()
    for b in (StartBlock(), DecideImageBlock(), KeyBlock(), ExitBlock()):
        reg.register(b)
    code = (
        "def decide(ctx, image):\n"
        "    gray = image.mean(axis=2)\n"
        "    _, x = np.unravel_index(np.argmax(gray), gray.shape)\n"
        "    return 'right' if x >= image.shape[1] / 2 else 'left'\n"
    )
    nodes = {
        "s": Node("s", "start", 0, 0, {}, ["out", "error"]),
        "d": Node(
            "d",
            "decide_image",
            0,
            0,
            {"region": "r1", "scale": 50, "code": code},
            ["left", "right", "error"],
        ),
        "k": Node(
            "k",
            "key",
            0,
            0,
            {"key": "d", "times": 2, "hold_ms": 0, "interval_ms": 0},
            ["out", "error"],
        ),
        "e": Node("e", "exit", 0, 0, {}, []),
    }
    edges = [
        Edge("s", "out", "d"),
        Edge("d", "right", "k"),
        Edge("k", "out", "e"),
    ]
    flow = Flow(1, "walk", m, {"r1": Region("r1", "screen", 0, 0, 80, 40)}, nodes, edges)
    inp = RecordingInput()
    env = BlockEnv(FakeCapture(frame, m), inp, flow.regions, stop_flag=threading.Event())
    res = Scheduler(flow, reg, env).run()
    assert res.status == "exited"
    assert inp.events == [("key_down", 0, 0, "d"), ("key_up", 0, 0, "d")] * 2
