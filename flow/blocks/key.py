from flow.blocks.base import BlockEnv, BlockSpec
from flow.engine.context import ExecutionContext
from flow.engine.errors import ConfigError, RunStopped
from flow.engine.graph import Node
from flow.platform.base import resolve_key_name


class KeyBlock(BlockSpec):
    type = "key"
    label = "Key"
    description = "Hold and repeat a key"

    def default_config(self) -> dict:
        return {"key": "w", "times": 1, "hold_ms": 100, "interval_ms": 100}

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        cfg = node.config
        errors: list[str] = []
        key = str(cfg.get("key", "")).strip()
        if not key:
            errors.append("key is required")
        elif any(character.isspace() for character in key):
            errors.append("key must be a single key name")
        else:
            try:
                resolve_key_name(key)
            except ValueError:
                errors.append(
                    f"unsupported key {key!r}; use a name like w, a, s, d, space, shift, left, up"
                )
        try:
            times = int(cfg.get("times", 1))
        except (TypeError, ValueError):
            errors.append("times must be a number")
            times = 1
        if times < 1:
            errors.append("times must be >= 1")
        for name in ("hold_ms", "interval_ms"):
            try:
                value = int(cfg.get(name, 0))
            except (TypeError, ValueError):
                errors.append(f"{name} must be a number")
                continue
            if value < 0:
                errors.append(f"{name} must be >= 0")
        return errors

    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        cfg = node.config
        key = str(cfg.get("key", "")).strip()
        times = int(cfg.get("times", 1))
        hold = int(cfg.get("hold_ms", 0))
        interval = int(cfg.get("interval_ms", 0))
        if not key:
            raise ConfigError("key is required")
        try:
            resolve_key_name(key)
        except ValueError as exc:
            raise ConfigError(str(exc)) from exc

        if env.dry_run:
            env.log(f"dry-run key {key!r} x{times} hold={hold}ms interval={interval}ms")
            total = times * hold + max(0, times - 1) * interval
            if total > 0 and env.stop_flag.wait(total / 1000.0):
                raise RunStopped()
            return "out"

        env.log(f"key {key!r} x{times} hold={hold}ms interval={interval}ms")
        for index in range(times):
            if env.stop_flag.is_set():
                raise RunStopped()
            env.input.key_down(key)
            try:
                if hold > 0 and env.stop_flag.wait(hold / 1000.0):
                    raise RunStopped()
            finally:
                env.input.key_up(key)
            if index + 1 < times and interval > 0 and env.stop_flag.wait(interval / 1000.0):
                raise RunStopped()
        return "out"
