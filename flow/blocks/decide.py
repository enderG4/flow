import builtins
import math
import re
import time

from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError
from flow.engine.graph import Node

_ALLOWED_BUILTINS = (
    "len", "str", "int", "float", "bool", "list", "dict", "tuple", "set",
    "min", "max", "sum", "any", "all", "abs", "round", "sorted",
    "enumerate", "range", "isinstance", "print", "True", "False", "None",
)


def _namespace(code: str) -> dict:
    safe = {name: getattr(builtins, name) for name in _ALLOWED_BUILTINS if hasattr(builtins, name)}
    ns: dict = {"__builtins__": safe, "re": re, "math": math, "time": time}
    exec(compile(code, "<decide>", "exec"), ns, ns)
    return ns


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
            ns = _namespace(node.config.get("code", ""))
        except Exception as exc:
            return errors + [f"code does not compile: {exc}"]
        if not callable(ns.get("decide")):
            errors.append("code must define a callable decide(ctx)")
        return errors

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv | None) -> str | None:
        try:
            ns = _namespace(node.config.get("code", ""))
        except Exception as exc:
            raise BlockError(f"decide failed to compile: {exc}") from exc
        func = ns.get("decide")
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
        return result
