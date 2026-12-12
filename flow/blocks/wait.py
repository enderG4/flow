import re
import time

from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import ConfigError, RunStopped
from flow.engine.graph import Node
from flow.platform.retry import grab_with_retry
from flow.vision.ocr import OcrOptions, read


class WaitBlock(BlockSpec):
    type = "wait"
    label = "Wait"
    description = "Poll until text matches"

    def default_config(self) -> dict:
        return {
            "region": "",
            "mode": "contains",
            "pattern": "",
            "interval_ms": 250,
            "timeout_ms": 30000,
            "case_sensitive": False,
        }

    def ports(self, node: Node | None) -> list[str]:
        return ["matched", "timeout", "error"]

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        cfg = node.config
        errors: list[str] = []
        if cfg.get("region") not in env.regions:
            errors.append(f"region {cfg.get('region')!r} is not defined")
        mode = cfg.get("mode", "contains")
        if mode in ("contains", "regex") and not cfg.get("pattern"):
            errors.append("pattern is required for contains/regex")
        if mode == "regex":
            try:
                re.compile(cfg.get("pattern", ""))
            except re.error as exc:
                errors.append(f"invalid regex: {exc}")
        return errors

    def _match(self, text: str, cfg: dict) -> tuple[bool, list[str]]:
        mode = cfg.get("mode", "contains")
        case_sensitive = cfg.get("case_sensitive", False)
        pattern = cfg.get("pattern", "")
        if mode == "nonempty":
            return (text.strip() != "", [])
        hay, needle = (text, pattern) if case_sensitive else (text.lower(), pattern.lower())
        if mode == "contains":
            return (needle in hay, [])
        if mode == "regex":
            flags = 0 if case_sensitive else re.IGNORECASE
            m = re.search(pattern, text, flags)
            if m:
                return (True, [g for g in m.groups() if g is not None])
            return (False, [])
        raise ConfigError(f"unknown wait mode {mode!r}")

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        cfg = node.config
        region = env.regions[cfg["region"]]
        opts = OcrOptions(preset=cfg.get("preset", "auto"))
        interval = max(cfg.get("interval_ms", 250), 1) / 1000.0
        deadline = time.monotonic() + cfg.get("timeout_ms", 30000) / 1000.0

        while time.monotonic() < deadline:
            if env.stop_flag.is_set():
                raise RunStopped()
            img = grab_with_retry(env.capture, region)
            env.capture_hook(region.id, img)
            text = read(img, opts)
            env.log(f"wait {region.id} {region.w}x{region.h} @ {region.x},{region.y}: {text!r}")
            if env.stop_flag.is_set():
                raise RunStopped()
            matched, groups = self._match(text, cfg)
            if matched:
                ctx.text = text
                ctx.region = region
                ctx.timestamp = time.time()
                ctx.matches = groups
                return "matched"
            if env.stop_flag.wait(interval):
                raise RunStopped()

        env.log(f"wait {region.id}: timeout after {cfg.get('timeout_ms', 30000)}ms")
        return "timeout"
