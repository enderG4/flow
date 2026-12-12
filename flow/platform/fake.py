import numpy as np

from flow.engine.graph import MonitorInfo
from flow.platform.base import crop_monitor
from flow.regions.model import Region


class FakeCapture:
    def __init__(self, frame: np.ndarray, monitor: MonitorInfo) -> None:
        self.frame = frame
        self._monitor = monitor

    def set_frame(self, frame: np.ndarray) -> None:
        self.frame = frame

    def monitor(self) -> MonitorInfo:
        return self._monitor

    def grab(self, region: Region) -> np.ndarray:
        return crop_monitor(self.frame, region)

    def close(self) -> None:
        pass


class RecordingInput:
    def __init__(self) -> None:
        self.events: list[tuple[str, int, int, str]] = []

    def move(self, x: int, y: int, duration_ms: int = 0) -> None:
        self.events.append(("move", x, y, ""))

    def click(self, x: int, y: int, button: str = "left") -> None:
        self.events.append(("click", x, y, button))

    def key(self, name: str) -> None:
        self.events.append(("key", 0, 0, name))

    def key_down(self, name: str) -> None:
        self.events.append(("key_down", 0, 0, name))

    def key_up(self, name: str) -> None:
        self.events.append(("key_up", 0, 0, name))

    def close(self) -> None:
        pass
