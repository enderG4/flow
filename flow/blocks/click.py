from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import Node


class ClickBlock(BlockSpec):
    type = "click"
    label = "Click"
    description = "Click a screen coordinate"

    def default_config(self) -> dict:
        return {
            "x": 0,
            "y": 0,
            "button": "left",
            "move_duration_ms": 80,
            "post_delay_ms": 0,
        }

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        cfg = node.config
        x, y = int(cfg.get("x", 0)), int(cfg.get("y", 0))
        button = cfg.get("button", "left")
        if env.dry_run:
            env.log(f"dry-run click {x},{y} {button}")
        else:
            env.log(f"click {x},{y} {button}")
            env.input.move(x, y, int(cfg.get("move_duration_ms", 80)))
            env.input.click(x, y, button)
        delay = int(cfg.get("post_delay_ms", 0))
        if delay > 0 and env.stop_flag.wait(delay / 1000.0):
            raise RunStopped()
        return "out"
