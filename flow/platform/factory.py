import os
import sys

from flow.persistence.config import AppConfig
from flow.platform.base import CaptureBackend, InputBackend


def detect_platform(env: dict[str, str]) -> str:
    if env.get("XDG_SESSION_TYPE") == "wayland":
        return "wayland"
    if env.get("DISPLAY"):
        return "x11"
    if sys.platform == "win32":
        return "windows"
    return "unsupported"


def create_platform(
    config: AppConfig | None = None, *, backend: str | None = None
) -> tuple[CaptureBackend, InputBackend]:
    name = backend or (config.backend if config else None) or detect_platform(dict(os.environ))

    if name == "wayland":
        from flow.platform.wayland.capture_portal import PortalCapture, make_gst_frame_supplier
        from flow.platform.wayland.input_uinput import UinputBackend
        from flow.platform.wayland.portal_session import PortalSession

        session = PortalSession(config.portal_restore_token if config else None)
        stream = session.ensure()
        supplier = make_gst_frame_supplier(stream.node_id, stream.fd)
        return PortalCapture(supplier, stream.monitor), UinputBackend(stream.monitor)

    raise NotImplementedError(f"platform {name!r} is not implemented yet")
