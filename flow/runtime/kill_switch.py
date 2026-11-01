import select
import threading

from evdev import InputDevice, ecodes

EV_KEY = ecodes.EV_KEY


def key_code_for(name: str) -> int:
    return getattr(ecodes, f"KEY_{name.upper()}")


def is_kill_event(event, key_code: int) -> bool:
    return event.type == EV_KEY and event.code == key_code and event.value == 1


class KillSwitch(threading.Thread):
    """Global stop key: reads /dev/input keyboards and sets the stop flag.

    Only the configured keycode is compared; no other keystroke is logged or
    retained.
    """

    def __init__(self, key_name: str, stop_flag: threading.Event, devices=None) -> None:
        super().__init__(daemon=True)
        self.key_code = key_code_for(key_name)
        self.stop_flag = stop_flag
        self._devices = devices
        self._running = True

    def _discover(self) -> list:
        found = []
        for path in select_evdev_paths():
            try:
                dev = InputDevice(path)
            except OSError:
                continue
            keys = dev.capabilities().get(EV_KEY, [])
            if self.key_code in keys:
                found.append(dev)
        return found

    def stop(self) -> None:
        self._running = False
        for dev in self._devices or []:
            try:
                dev.close()
            except OSError:
                pass

    def run(self) -> None:
        devices = self._devices if self._devices is not None else self._discover()
        self._devices = devices
        if not devices:
            return
        try:
            while self._running:
                ready, _, _ = select.select(devices, [], [], 0.2)
                for dev in ready:
                    for event in dev.read():
                        if is_kill_event(event, self.key_code):
                            self.stop_flag.set()
                            return
        except (OSError, ValueError):
            return


def select_evdev_paths() -> list[str]:
    from evdev import list_devices

    return list(list_devices())
