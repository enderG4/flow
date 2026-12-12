import time
from dataclasses import dataclass
from typing import Callable

from flow.blocks.base import BlockEnv
from flow.engine.context import ExecutionContext
from flow.engine.errors import RunStopped
from flow.engine.graph import Flow
from flow.engine.registry import BlockRegistry


@dataclass
class RunResult:
    status: str
    steps: int
    node_id: str | None = None
    error: str | None = None


class Scheduler:
    def __init__(
        self,
        flow: Flow,
        registry: BlockRegistry,
        env: BlockEnv,
        *,
        max_steps: int = 10_000,
        time_limit_s: float | None = None,
        on_event: Callable[[str, dict], None] | None = None,
    ) -> None:
        self.flow = flow
        self.registry = registry
        self.env = env
        self.max_steps = max_steps
        self.time_limit_s = time_limit_s
        self.on_event = on_event

    def _emit(self, event: str, data: dict) -> None:
        if self.on_event is not None:
            self.on_event(event, data)

    def run(self) -> RunResult:
        errors = self.flow.validate()
        for node in self.flow.nodes.values():
            try:
                spec = self.registry.get(node.type)
            except KeyError:
                errors.append(f"unknown block type {node.type!r}")
                continue
            errors.extend(f"{node.id}: {message}" for message in spec.validate(node, self.env))
        if errors:
            return RunResult("error", 0, error="; ".join(errors))

        try:
            node = self.flow.start_node()
        except Exception as exc:
            return RunResult("error", 0, error=str(exc))

        ctx = ExecutionContext()
        steps = 0
        started = time.monotonic()

        while steps < self.max_steps:
            if self.env.stop_flag.is_set():
                return RunResult("stopped", steps, node.id)
            if self.time_limit_s is not None and time.monotonic() - started > self.time_limit_s:
                return RunResult("time_limit", steps, node.id)

            try:
                spec = self.registry.get(node.type)
            except KeyError:
                return RunResult("error", steps, node.id, f"unknown block type {node.type!r}")

            ctx.step = steps
            self._emit("active", {"node_id": node.id})
            try:
                port = spec.run(node, ctx, self.env)
            except RunStopped:
                return RunResult("stopped", steps, node.id)
            except Exception as exc:
                self._emit("error", {"node_id": node.id, "message": str(exc)})
                if self.flow.outgoing(node.id, "error") is not None:
                    node = self.flow.next_node(node.id, "error")
                    steps += 1
                    continue
                return RunResult("error", steps, node.id, str(exc))

            steps += 1
            self._emit("step", {"node_id": node.id, "port": port, "text": ctx.text})

            if port is None:
                return RunResult("exited", steps, node.id)
            if port not in node.ports:
                return RunResult("error", steps, node.id, f"node {node.id!r} returned unknown port {port!r}")

            nxt = self.flow.next_node(node.id, port)
            if nxt is None:
                return RunResult("error", steps, node.id, f"port {port!r} on node {node.id!r} is not wired")
            node = nxt

        return RunResult("step_limit", steps, node.id)
