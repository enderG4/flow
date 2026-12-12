from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import Node


class SleepBlock(BlockSpec):
    type = "sleep"
    label = "Sleep"
    description = "Wait a fixed duration"

    def default_config(self) -> dict:
        return {"duration_ms": 1000}

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        try:
            duration = int(node.config.get("duration_ms", 0))
        except (TypeError, ValueError):
            return ["duration_ms must be a number"]
        return [] if duration >= 0 else ["duration_ms must be >= 0"]

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        duration = int(node.config.get("duration_ms", 0))
        env.log(f"sleep {duration}ms")
        if duration > 0 and env.stop_flag.wait(duration / 1000.0):
            raise RunStopped()
        return "out"
