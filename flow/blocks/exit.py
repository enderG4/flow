from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.graph import Node


class ExitBlock(BlockSpec):
    type = "exit"
    label = "Exit"
    description = "End the run"

    def ports(self, node: Node | None) -> list[str]:
        return []

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv | None) -> str | None:
        if env is not None:
            env.log("exit")
        return None
