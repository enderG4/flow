import uuid
from dataclasses import dataclass

MONITOR = 1
WINDOW = 2
CURSOR_HIDDEN = 1
CURSOR_EMBEDDED = 2

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SCREENCAST_IFACE = "org.freedesktop.portal.ScreenCast"
REQUEST_IFACE = "org.freedesktop.portal.Request"
REQUEST_TIMEOUT_S = 300


def new_token(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def build_create_session_options(handle_token: str, session_handle_token: str) -> dict:
    return {"handle_token": handle_token, "session_handle_token": session_handle_token}


def build_select_sources_options(restore_token: str | None) -> dict:
    options: dict = {"types": MONITOR, "multiple": False, "cursor_mode": CURSOR_HIDDEN, "persist_mode": 2}
    if restore_token:
        options["restore_token"] = restore_token
    return options


def stream_props_to_monitor(name: str, props: dict):
    from flow.engine.graph import MonitorInfo

    pos = props.get("position", (0, 0))
    size = props.get("size", (0, 0))
    return MonitorInfo(name, int(pos[0]), int(pos[1]), int(size[0]), int(size[1]))


def dbus_options(options: dict):
    import dbus

    converted = {}
    for key, value in options.items():
        if isinstance(value, bool):
            converted[key] = dbus.Boolean(value)
        elif isinstance(value, int):
            converted[key] = dbus.UInt32(value)
        else:
            converted[key] = dbus.String(str(value))
    return dbus.Dictionary(converted, signature="sv")


@dataclass
class PortalStream:
    node_id: int
    monitor: object
    fd: int
    restore_token: str | None = None


class PortalSession:
    """Live XDG portal ScreenCast session. Live paths are verified by smoke test."""

    def __init__(self, restore_token: str | None = None) -> None:
        self.restore_token = restore_token
        self._stream: PortalStream | None = None
        self._bus = None

    def ensure(self) -> PortalStream:
        if self._stream is not None:
            return self._stream

        import dbus
        import dbus.mainloop.glib
        from gi.repository import GLib

        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        self._bus = bus = dbus.SessionBus()
        portal = bus.get_object(PORTAL_BUS, PORTAL_PATH)
        screencast = dbus.Interface(portal, SCREENCAST_IFACE)
        sender = bus.get_unique_name().lstrip(":").replace(".", "_")

        def call(method: str, *args, options: dict) -> dict:
            handle_token = options.setdefault("handle_token", new_token(method.lower()))
            predicted = f"{PORTAL_PATH}/request/{sender}/{handle_token}"
            loop = GLib.MainLoop()
            result: dict = {}

            def on_response(response, results):
                result["response"] = int(response)
                result["results"] = results
                loop.quit()

            match = bus.add_signal_receiver(
                on_response,
                signal_name="Response",
                dbus_interface=REQUEST_IFACE,
                path=predicted,
            )
            timeout_id = GLib.timeout_add_seconds(REQUEST_TIMEOUT_S, lambda: (loop.quit(), False)[1])
            try:
                request_path = getattr(screencast, method)(*args, dbus_options(options))
                if str(request_path) != predicted:
                    match.remove()
                    match = bus.add_signal_receiver(
                        on_response,
                        signal_name="Response",
                        dbus_interface=REQUEST_IFACE,
                        path=str(request_path),
                    )
                loop.run()
            finally:
                GLib.source_remove(timeout_id)
                match.remove()
            if "response" not in result:
                raise RuntimeError(f"portal {method} timed out after {REQUEST_TIMEOUT_S}s")
            if result["response"] != 0:
                raise RuntimeError(f"portal {method} failed with response {result['response']}")
            return result.get("results", {})

        results = call(
            "CreateSession",
            options=build_create_session_options(new_token("create"), new_token("session")),
        )
        session_handle = dbus.ObjectPath(results["session_handle"])

        select_options = build_select_sources_options(self.restore_token)
        select_options["handle_token"] = new_token("sources")
        call("SelectSources", session_handle, options=select_options)

        start_results = call(
            "Start",
            session_handle,
            "",
            options={"handle_token": new_token("start")},
        )
        streams = start_results.get("streams", [])
        if not streams:
            raise RuntimeError("portal returned no streams")
        node_id, props = streams[0]
        props = dict(props)
        token = None
        if "restore_token" in start_results:
            token = str(start_results["restore_token"])
        self.restore_token = token or self.restore_token

        fd_obj = screencast.OpenPipeWireRemote(session_handle, dbus_options({}))
        fd = fd_obj.take() if hasattr(fd_obj, "take") else int(fd_obj)

        self._stream = PortalStream(int(node_id), stream_props_to_monitor("portal", props), fd, token)
        return self._stream
