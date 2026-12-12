import os
import select

import numpy as np

from flow.engine.graph import MonitorInfo
from flow.platform.base import CaptureBackend
from flow.regions.model import Region

KWIN_BUS = "org.kde.KWin"
KWIN_PATH = "/org/kde/KWin/ScreenShot2"
KWIN_IFACE = "org.kde.KWin.ScreenShot2"

FORMAT_RGBX8888 = 16
FORMAT_RGBA8888 = 17
SUPPORTED_FORMATS = (FORMAT_RGBX8888, FORMAT_RGBA8888)
READ_TIMEOUT_S = 5.0


def kwin_available() -> bool:
    try:
        import dbus

        from flow.platform.wayland import attach_dbus_mainloop

        attach_dbus_mainloop()
        return bool(dbus.SessionBus().name_has_owner(KWIN_BUS))
    except Exception:
        return False


def frame_from_bytes(data: bytes, width: int, height: int, stride: int) -> np.ndarray:
    pixels_per_row = stride // 4
    rows = np.frombuffer(data, dtype=np.uint8)[: stride * height].reshape(height, pixels_per_row, 4)
    rgb = rows[:, :width, :3]
    return np.ascontiguousarray(rgb[:, :, ::-1])


def read_pipe(fd: int, size: int, timeout: float = READ_TIMEOUT_S) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        ready, _, _ = select.select([fd], [], [], timeout)
        if not ready:
            raise RuntimeError("KWin capture timed out")
        chunk = os.read(fd, remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


class KwinCapture(CaptureBackend):
    """KDE KWin ScreenShot2 capture. Silent: no portal permission dialog."""

    def __init__(self, monitor: MonitorInfo | None = None) -> None:
        self._monitor = monitor
        self._iface = None
        self._bus = None

    def _interface(self):
        if self._iface is None:
            import dbus

            self._bus = dbus.SessionBus()
            obj = self._bus.get_object(KWIN_BUS, KWIN_PATH)
            self._iface = dbus.Interface(obj, KWIN_IFACE)
        return self._iface

    def _capture(self, method: str, *args) -> tuple[np.ndarray, int, int]:
        import dbus

        iface = self._interface()
        read_fd, write_fd = os.pipe()
        try:
            try:
                results = getattr(iface, method)(
                    *args,
                    dbus.Dictionary({}, signature="sv"),
                    dbus.types.UnixFd(write_fd),
                )
            except Exception as exc:
                raise RuntimeError(f"KWin capture failed: {exc}") from exc
            finally:
                os.close(write_fd)

            width = int(results["width"])
            height = int(results["height"])
            stride = int(results["stride"])
            image_format = int(results.get("format", FORMAT_RGBX8888))
            if image_format not in SUPPORTED_FORMATS:
                raise RuntimeError(f"unsupported KWin image format {image_format}")
            data = read_pipe(read_fd, stride * height)
        finally:
            os.close(read_fd)
        if len(data) < stride * height:
            raise RuntimeError("KWin capture returned a truncated image")
        return frame_from_bytes(data, width, height, stride), width, height

    def monitor(self) -> MonitorInfo:
        if self._monitor is None:
            _, width, height = self._capture("CaptureActiveScreen")
            self._monitor = MonitorInfo("KWin", 0, 0, width, height)
        return self._monitor

    def grab(self, region: Region) -> np.ndarray:
        frame, _, _ = self._capture("CaptureArea", region.x, region.y, region.w, region.h)
        return frame

    def close(self) -> None:
        self._iface = None
        self._bus = None
