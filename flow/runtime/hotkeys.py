import select
import threading
import time

from PySide6.QtCore import QObject, Signal
from evdev import InputDevice, ecodes as e, list_devices

from flow.runtime.kill_switch import key_code_for


def is_key_down(event, code: int) -> bool:
    return event.type == e.EV_KEY and event.code == code and event.value == 1


class GlobalHotkeys(QObject):
    """Always-on global run toggle + stop keys (works while the game is focused)."""

    toggle = Signal()
    stop = Signal()

    def __init__(self, toggle_key: str, stop_key: str, stop_flag, devices=None, parent=None) -> None:
        super().__init__(parent)
        self.toggle_code = key_code_for(toggle_key)
        self.stop_code = key_code_for(stop_key)
        self.stop_flag = stop_flag
        self._devices = devices
        self._running = True
        self._last_toggle = 0.0
        self._last_stop = 0.0
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def shutdown(self) -> None:
        self._running = False
        for device in self._devices or []:
            try:
                device.close()
            except OSError:
                pass

    def _discover(self) -> list:
        found = []
        for path in list(list_devices()):
            try:
                device = InputDevice(path)
            except OSError:
                continue
            keys = device.capabilities().get(e.EV_KEY, [])
            if self.toggle_code in keys or self.stop_code in keys:
                found.append(device)
        return found

    def _run(self) -> None:
        devices = self._devices if self._devices is not None else self._discover()
        self._devices = devices
        if not devices:
            return
        try:
            while self._running:
                ready, _, _ = select.select(devices, [], [], 0.2)
                for device in ready:
                    for event in device.read():
                        if not self._running:
                            return
                        now = time.monotonic()
                        if is_key_down(event, self.stop_code):
                            if now - self._last_stop >= 0.35:
                                self._last_stop = now
                                self.stop_flag.set()
                                self.stop.emit()
                        elif is_key_down(event, self.toggle_code):
                            if now - self._last_toggle >= 0.35:
                                self._last_toggle = now
                                self.toggle.emit()
        except (OSError, ValueError):
            return
