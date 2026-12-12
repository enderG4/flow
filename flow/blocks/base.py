import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable

from flow.engine.context import ExecutionContext
from flow.engine.graph import Node
from flow.regions.model import Region

if TYPE_CHECKING:
    from flow.platform.base import CaptureBackend, InputBackend


@dataclass
class BlockEnv:
    capture: "CaptureBackend | None"
    input: "InputBackend | None"
    regions: dict[str, Region]
    dry_run: bool = False
    stop_flag: threading.Event = field(default_factory=threading.Event)
    log: Callable[[str], None] = field(default=lambda message: None)
    capture_hook: Callable[[str, Any], None] = field(default=lambda region_id, frame: None)


class BlockSpec(ABC):
    type: str = ""
    label: str = ""
    description: str = ""

    def ports(self, node: Node | None) -> list[str]:
        return ["out", "error"]

    def default_config(self) -> dict[str, Any]:
        return {}

    def validate(self, node: Node, env: BlockEnv) -> list[str]:
        return []

    @abstractmethod
    def run(self, node: Node, ctx: ExecutionContext, env: BlockEnv) -> str | None:
        """Perform the block's work; return the next port, or None to stop."""
