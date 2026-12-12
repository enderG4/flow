from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.graph import Node


class StartBlock(BlockSpec):
    type = "start"
    label = "Start"
    description = "Entry point of the flow"

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv | None) -> str | None:
        if env is not None:
            env.log("start")
        return "out"
