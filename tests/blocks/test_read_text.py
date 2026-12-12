from flow.blocks.base import BlockEnv
from flow.blocks.read_text import ReadTextBlock
from flow.engine.context import ExecutionContext
from flow.engine.graph import MonitorInfo, Node
from flow.platform.fake import FakeCapture
from flow.regions.model import Region
from tests.helpers import render_text


def env_for(frame):
    return BlockEnv(
        FakeCapture(frame, MonitorInfo("m", 0, 0, frame.shape[1], frame.shape[0])),
        None,
        {"r1": Region("r1", "box", 0, 0, frame.shape[1], frame.shape[0])},
    )


def test_read_sets_context_text():
    frame = render_text("HELLO WORLD")
    env = env_for(frame)
    node = Node("n", "read_text", 0, 0, {"region": "r1", "preset": "single-line"}, ["out", "error"])
    ctx = ExecutionContext()
    assert ReadTextBlock().run(node, ctx, env) == "out"
    assert "HELLO" in ctx.text.upper()


def test_read_calls_capture_hook():
    frame = render_text("HELLO WORLD")
    env = env_for(frame)
    seen: list[tuple[str, tuple]] = []
    env.capture_hook = lambda region_id, img: seen.append((region_id, img.shape))
    node = Node("n", "read_text", 0, 0, {"region": "r1", "preset": "single-line"}, ["out", "error"])
    ReadTextBlock().run(node, ExecutionContext(), env)
    assert seen == [("r1", frame.shape)]


def test_capture_failure_raises():
    class Broken:
        def grab(self, region):
            raise RuntimeError("no frames")

    env = BlockEnv(Broken(), None, {"r1": Region("r1", "box", 0, 0, 10, 10)})
    node = Node("n", "read_text", 0, 0, {"region": "r1", "preset": "auto"}, ["out", "error"])
    try:
        ReadTextBlock().run(node, ExecutionContext(), env)
        assert False, "expected exception"
    except RuntimeError:
        pass
