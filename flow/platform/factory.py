import os
import sys

from flow.persistence.config import DEFAULT_CONFIG_PATH, AppConfig, save_config
from flow.platform.base import CaptureBackend, InputBackend


def detect_platform(env: dict[str, str]) -> str:
    if env.get("XDG_SESSION_TYPE") == "wayland":
        return "wayland"
    if env.get("DISPLAY"):
        return "x11"
    if sys.platform == "win32":
        return "windows"
    return "unsupported"


def choose_capture_backend(preference: str, kwin_present: bool) -> str:
    if preference in ("kwin", "portal"):
        return preference
    return "kwin" if kwin_present else "portal"


def create_platform(
    config: AppConfig | None = None, *, backend: str | None = None
) -> tuple[CaptureBackend, InputBackend]:
    name = backend or (config.backend if config else None) or detect_platform(dict(os.environ))

    if name == "wayland":
        from flow.platform.wayland import attach_dbus_mainloop
        from flow.platform.wayland.capture_kwin import KwinCapture, kwin_available
        from flow.platform.wayland.input_uinput import UinputBackend

        attach_dbus_mainloop()
        preference = config.capture if config else "auto"
        if choose_capture_backend(preference, kwin_available()) == "kwin":
            capture = KwinCapture()
            return capture, UinputBackend(capture.monitor())

        from flow.platform.wayland.capture_portal import PortalCapture, make_gst_frame_supplier
        from flow.platform.wayland.portal_session import PortalSession

        session = PortalSession(config.portal_restore_token if config else None)
        stream = session.ensure()
        if config is not None and stream.restore_token and config.portal_restore_token != stream.restore_token:
            config.portal_restore_token = stream.restore_token
            try:
                save_config(config, DEFAULT_CONFIG_PATH)
            except OSError:
                pass
        holder: dict = {}

        def supplier() -> object:
            return holder["fn"]()

        capture = PortalCapture(supplier, stream.monitor)

        def rebuild() -> None:
            holder["fn"] = make_gst_frame_supplier(stream.node_id, stream.fd)

        rebuild()
        capture.rebuild = rebuild
        return capture, UinputBackend(stream.monitor)

    raise NotImplementedError(f"platform {name!r} is not implemented yet")
