import time

from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import Node
from flow.platform.retry import grab_with_retry
from flow.vision.ocr import OcrOptions, read


class ReadTextBlock(BlockSpec):
    type = "read_text"
    label = "Read Text"
    description = "OCR a screen region"

    def default_config(self) -> dict:
        return {"region": "", "preset": "auto", "psm": None}

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        region_id = node.config.get("region")
        if region_id not in env.regions:
            return [f"region {region_id!r} is not defined"]
        return []

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        region = env.regions[node.config["region"]]
        if env.stop_flag.is_set():
            raise RunStopped()
        env.log(f"capture {region.id} {region.w}x{region.h} at {region.x},{region.y}")
        img = grab_with_retry(env.capture, region)
        env.capture_hook(region.id, img)
        opts = OcrOptions(preset=node.config.get("preset", "auto"), psm=node.config.get("psm"))
        ctx.text = read(img, opts)
        if env.stop_flag.is_set():
            raise RunStopped()
        env.log(f"ocr {region.id}: {ctx.text!r}")
        ctx.region = region
        ctx.timestamp = time.time()
        return "out"
