import time

from evdev import AbsInfo, UInput
from evdev import ecodes as e

from flow.engine.graph import MonitorInfo
from flow.platform.base import KEY_NAMES, InputBackend, resolve_key_name

_KEY_CODES = {
    name: getattr(e, f"KEY_{name}") for name in KEY_NAMES if hasattr(e, f"KEY_{name}")
}


def abs_coords(x: int, y: int, monitor: MonitorInfo) -> tuple[int, int]:
    gx = min(max(int(x) + monitor.x, monitor.x), monitor.x + monitor.width - 1)
    gy = min(max(int(y) + monitor.y, monitor.y), monitor.y + monitor.height - 1)
    return gx, gy


def key_code(name: str) -> int:
    canonical = resolve_key_name(name)
    code = _KEY_CODES.get(canonical)
    if code is None:
        raise ValueError(f"unknown key {name!r}")
    return code


class UinputBackend(InputBackend):
    def __init__(self, monitor: MonitorInfo) -> None:
        self.monitor = monitor
        self._uv = UInput(
            {
                e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, *_KEY_CODES.values()],
                e.EV_ABS: [
                    (e.ABS_X, AbsInfo(0, 0, monitor.x + monitor.width - 1, 0, 0, 0)),
                    (e.ABS_Y, AbsInfo(0, 0, monitor.y + monitor.height - 1, 0, 0, 0)),
                ],
            },
            name="flow-virtual-mouse",
        )
        time.sleep(0.5)

    def move(self, x: int, y: int, duration_ms: int = 0) -> None:
        gx, gy = abs_coords(x, y, self.monitor)
        self._uv.write(e.EV_ABS, e.ABS_X, gx)
        self._uv.write(e.EV_ABS, e.ABS_Y, gy)
        self._uv.syn()

    def click(self, x: int, y: int, button: str = "left") -> None:
        self.move(x, y)
        code = e.BTN_RIGHT if button == "right" else e.BTN_LEFT
        self._uv.write(e.EV_KEY, code, 1)
        self._uv.syn()
        self._uv.write(e.EV_KEY, code, 0)
        self._uv.syn()

    def key_down(self, name: str) -> None:
        self._uv.write(e.EV_KEY, key_code(name), 1)
        self._uv.syn()

    def key_up(self, name: str) -> None:
        self._uv.write(e.EV_KEY, key_code(name), 0)
        self._uv.syn()

    def key(self, name: str) -> None:
        self.key_down(name)
        self.key_up(name)

    def close(self) -> None:
        self._uv.close()
