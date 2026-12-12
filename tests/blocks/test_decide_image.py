import numpy as np
import pytest

from flow.blocks.base import BlockEnv
from flow.blocks.decide_image import DecideImageBlock
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError
from flow.engine.graph import MonitorInfo, Node
from flow.platform.fake import FakeCapture
from flow.regions.model import Region

DEFAULT_PORTS = ("accept", "other", "error")


def frame_with_bright_right():
    frame = np.zeros((40, 80, 3), dtype=np.uint8)
    frame[5:10, 60:70] = 255
    return frame


def node(code, ports=DEFAULT_PORTS, **cfg):
    base = {"region": "r1", "scale": 100, "code": code}
    base.update(cfg)
    return Node("d", "decide_image", 0, 0, base, list(ports))


def env_for(frame, **kwargs):
    region = Region("r1", "box", 0, 0, frame.shape[1], frame.shape[0])
    return BlockEnv(
        FakeCapture(frame, MonitorInfo("m", 0, 0, frame.shape[1], frame.shape[0])),
        None,
        {"r1": region},
        **kwargs,
    )


def test_routes_on_brightest_pixel():
    code = (
        "def decide(ctx, image):\n"
        "    gray = image.mean(axis=2)\n"
        "    _, x = np.unravel_index(np.argmax(gray), gray.shape)\n"
        "    return 'right' if x >= image.shape[1] / 2 else 'left'\n"
    )
    n = node(code, ports=("left", "right", "error"))
    assert DecideImageBlock().run(n, ExecutionContext(), env_for(frame_with_bright_right())) == "right"


def test_image_is_downscaled_before_decide():
    code = "def decide(ctx, image):\n    ctx.vars['shape'] = image.shape\n    return 'other'"
    n = node(code, scale=50)
    ctx = ExecutionContext()
    DecideImageBlock().run(n, ctx, env_for(frame_with_bright_right()))
    assert ctx.vars["shape"] == (20, 40, 3)


def test_scale_100_keeps_full_resolution():
    code = "def decide(ctx, image):\n    ctx.vars['shape'] = image.shape\n    return 'other'"
    ctx = ExecutionContext()
    DecideImageBlock().run(node(code, scale=100), ctx, env_for(frame_with_bright_right()))
    assert ctx.vars["shape"] == (40, 80, 3)


def test_capture_hook_receives_full_frame():
    seen: list[tuple[str, tuple]] = []
    frame = frame_with_bright_right()
    code = "def decide(ctx, image):\n    return 'other'"
    DecideImageBlock().run(
        node(code, scale=25),
        ExecutionContext(),
        env_for(frame, capture_hook=lambda region_id, img: seen.append((region_id, img.shape))),
    )
    assert seen == [("r1", (40, 80, 3))]


def test_sets_region_and_timestamp():
    code = "def decide(ctx, image):\n    return 'other'"
    ctx = ExecutionContext()
    DecideImageBlock().run(node(code), ctx, env_for(frame_with_bright_right()))
    assert ctx.region is not None and ctx.region.id == "r1"
    assert ctx.timestamp > 0


def test_decide_can_read_region_and_timestamp():
    code = (
        "def decide(ctx, image):\n"
        "    ctx.vars['region'] = ctx.region.id\n"
        "    ctx.vars['stamp'] = ctx.timestamp\n"
        "    return 'other'\n"
    )
    ctx = ExecutionContext()
    DecideImageBlock().run(node(code), ctx, env_for(frame_with_bright_right()))
    assert ctx.vars["region"] == "r1"
    assert ctx.vars["stamp"] > 0


def test_unknown_return_raises_block_error():
    code = "def decide(ctx, image):\n    return 'nope'"
    with pytest.raises(BlockError):
        DecideImageBlock().run(node(code), ExecutionContext(), env_for(frame_with_bright_right()))


def test_exception_raises_block_error():
    code = "def decide(ctx, image):\n    raise ValueError('boom')"
    with pytest.raises(BlockError):
        DecideImageBlock().run(node(code), ExecutionContext(), env_for(frame_with_bright_right()))


def test_validate_requires_region():
    n = node("def decide(ctx, image):\n    return 'other'")
    errors = DecideImageBlock().validate(n, BlockEnv(None, None, {}))
    assert any("not defined" in message for message in errors)


def test_validate_requires_error_port():
    n = node("def decide(ctx, image):\n    return 'other'", ports=("accept",))
    errors = DecideImageBlock().validate(n, BlockEnv(None, None, {"r1": Region("r1", "box", 0, 0, 8, 4)}))
    assert any("error" in message for message in errors)


def test_validate_rejects_scale_out_of_range():
    env = BlockEnv(None, None, {"r1": Region("r1", "box", 0, 0, 8, 4)})
    code = "def decide(ctx, image):\n    return 'other'"
    assert DecideImageBlock().validate(node(code, scale=0), env)
    assert DecideImageBlock().validate(node(code, scale=101), env)
    assert DecideImageBlock().validate(node(code, scale=50), env) == []


def test_validate_reports_compile_and_callable_errors():
    env = BlockEnv(None, None, {"r1": Region("r1", "box", 0, 0, 8, 4)})
    assert any("compile" in message for message in DecideImageBlock().validate(node("def ("), env))
    assert any("callable" in message for message in DecideImageBlock().validate(node("x = 1"), env))
