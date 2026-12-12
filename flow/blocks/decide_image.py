import time

from flow.blocks.base import BlockEnv, BlockSpec
from flow.blocks.sandbox import build_namespace
from flow.engine.context import ExecutionContext
from flow.engine.errors import BlockError, RunStopped
from flow.engine.graph import Node
from flow.platform.retry import grab_with_retry
from flow.vision.image import downscale


class DecideImageBlock(BlockSpec):
    type = "decide_image"
    label = "Decide Image"
    description = "Route by image pixels with a Python function"

    def default_config(self) -> dict:
        return {
            "region": "",
            "scale": 50,
            "code": "def decide(ctx, image):\n    return \"other\"",
        }

    def ports(self, node: Node | None) -> list[str]:
        return list(node.ports) if node is not None else ["accept", "other", "error"]

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        cfg = node.config
        errors: list[str] = []
        if "error" not in node.ports:
            errors.append("decide image must declare an 'error' port")
        if cfg.get("region") not in env.regions:
            errors.append(f"region {cfg.get('region')!r} is not defined")
        try:
            scale = int(cfg.get("scale", 50))
        except (TypeError, ValueError):
            errors.append("scale must be a number")
        else:
            if not 1 <= scale <= 100:
                errors.append("scale must be between 1 and 100")
        try:
            namespace = build_namespace(cfg.get("code", ""))
        except Exception as exc:
            return errors + [f"code does not compile: {exc}"]
        if not callable(namespace.get("decide")):
            errors.append("code must define a callable decide(ctx, image)")
        return errors

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        cfg = node.config
        region = env.regions[cfg["region"]]
        if env.stop_flag.is_set():
            raise RunStopped()
        env.log(f"capture {region.id} {region.w}x{region.h} at {region.x},{region.y}")
        frame = grab_with_retry(env.capture, region)
        env.capture_hook(region.id, frame)
        if env.stop_flag.is_set():
            raise RunStopped()

        scale = int(cfg.get("scale", 50))
        image = downscale(frame, scale)
        ctx.region = region
        ctx.timestamp = time.time()
        try:
            namespace = build_namespace(cfg.get("code", ""))
        except Exception as exc:
            raise BlockError(f"decide image failed to compile: {exc}") from exc
        func = namespace.get("decide")
        if not callable(func):
            raise BlockError("decide is not callable")

        try:
            result = func(ctx, image)
        except Exception as exc:
            raise BlockError(f"decide image failed: {exc}") from exc
        if not isinstance(result, str):
            raise BlockError(f"decide image must return a port name, got {type(result).__name__}")
        if result not in node.ports:
            raise BlockError(f"decide image returned undeclared port {result!r}")

        env.log(f"decide_image {node.id}: {image.shape[1]}x{image.shape[0]} -> {result!r}")
        return result
