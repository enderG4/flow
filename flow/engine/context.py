from dataclasses import dataclass, field
from typing import Any

from flow.regions.model import Region


@dataclass
class ExecutionContext:
    text: str = ""
    region: Region | None = None
    timestamp: float = 0.0
    step: int = 0
    vars: dict[str, Any] = field(default_factory=dict)
    matches: list[str] = field(default_factory=list)
