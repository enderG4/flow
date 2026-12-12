from typing import Protocol

import numpy as np

from flow.engine.graph import MonitorInfo
from flow.regions.model import Region

# Key vocabulary shared by the Key block validator and the uinput backend.
# Only these names are advertised by the virtual keyboard.
KEY_NAMES = (
    tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    + tuple("0123456789")
    + tuple(f"F{i}" for i in range(1, 13))
    + (
        "SPACE", "ENTER", "TAB", "ESC", "BACKSPACE", "INSERT", "DELETE", "HOME", "END",
        "PAGEUP", "PAGEDOWN", "UP", "DOWN", "LEFT", "RIGHT",
        "LEFTSHIFT", "RIGHTSHIFT", "LEFTCTRL", "RIGHTCTRL", "LEFTALT", "RIGHTALT",
    )
)
KEY_ALIASES = {
    "SHIFT": "LEFTSHIFT",
    "CTRL": "LEFTCTRL",
    "CONTROL": "LEFTCTRL",
    "ALT": "LEFTALT",
    "ESCAPE": "ESC",
    "RETURN": "ENTER",
}


def resolve_key_name(name: str) -> str:
    key = name.strip().upper()
    key = KEY_ALIASES.get(key, key)
    if key not in KEY_NAMES:
        raise ValueError(f"unsupported key {name!r}")
    return key


def crop_monitor(frame: np.ndarray, region: Region) -> np.ndarray:
    return frame[region.y : region.bottom, region.x : region.right]


class CaptureBackend(Protocol):
    def monitor(self) -> MonitorInfo: ...
    def grab(self, region: Region) -> np.ndarray: ...
    def close(self) -> None: ...


class InputBackend(Protocol):
    def move(self, x: int, y: int, duration_ms: int = 0) -> None: ...
    def click(self, x: int, y: int, button: str = "left") -> None: ...
    def key(self, name: str) -> None: ...
    def key_down(self, name: str) -> None: ...
    def key_up(self, name: str) -> None: ...
    def close(self) -> None: ...
