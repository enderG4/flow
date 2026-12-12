from flow.blocks.base import BlockEnv, BlockSpec
from flow.blocks.sandbox import build_namespace
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError
from flow.engine.graph import Node


class DecideBlock(BlockSpec):
    type = "decide"
    label = "Decide"
    description = "Route by parsed text with a Python function"

    def default_config(self) -> dict:
        return {"code": "def decide(ctx):\n    return \"error\""}

    def ports(self, node: Node | None) -> list[str]:
        return list(node.ports) if node is not None else ["accept", "other", "error"]

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        errors: list[str] = []
        if "error" not in node.ports:
            errors.append("decide must declare an 'error' port")
        try:
            namespace = build_namespace(node.config.get("code", ""))
        except Exception as exc:
            return errors + [f"code does not compile: {exc}"]
        if not callable(namespace.get("decide")):
            errors.append("code must define a callable decide(ctx)")
        return errors

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv | None) -> str | None:
        try:
            namespace = build_namespace(node.config.get("code", ""))
        except Exception as exc:
            raise BlockError(f"decide failed to compile: {exc}") from exc
        func = namespace.get("decide")
        if not callable(func):
            raise BlockError("decide is not callable")
        try:
            result = func(ctx)
        except Exception as exc:
            raise BlockError(f"decide failed: {exc}") from exc
        if not isinstance(result, str):
            raise BlockError(f"decide must return a port name, got {type(result).__name__}")
        if result not in node.ports:
            raise BlockError(f"decide returned undeclared port {result!r}")
        if env is not None:
            env.log(f"decide {node.id}: {ctx.text!r} -> {result!r}")
        return result
