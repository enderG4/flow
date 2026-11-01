from dataclasses import dataclass

MONITOR = 1
WINDOW = 2
CURSOR_HIDDEN = 1
CURSOR_EMBEDDED = 2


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


@dataclass
class PortalStream:
    node_id: int
    monitor: object
    fd: int
    restore_token: str | None = None


class PortalSession:
    """Live XDG portal ScreenCast session. Verified manually, not unit-tested."""

    def __init__(self, restore_token: str | None = None) -> None:
        self.restore_token = restore_token
        self._stream: PortalStream | None = None

    def ensure(self) -> PortalStream:
        if self._stream is not None:
            return self._stream

        import dbus
        import dbus.mainloop.glib
        from gi.repository import GLib

        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        bus = dbus.SessionBus()
        portal = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
        screencast = dbus.Interface(portal, "org.freedesktop.portal.ScreenCast")
        sender = bus.get_unique_name().lstrip(":").replace(".", "_")

        def call(method: str, *args, handle: str):
            request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{handle}"
            loop = GLib.MainLoop()
            result: dict = {}

            def on_response(response, results):
                result["response"] = int(response)
                result["results"] = results
                loop.quit()

            bus.add_signal_receiver(
                on_response,
                signal_name="Response",
                dbus_interface="org.freedesktop.portal.Request",
                path=request_path,
            )
            getattr(screencast, method)(*args, handle_token=dbus.String(handle), **{})
            GLib.timeout_add_seconds(120, lambda: (loop.quit(), False)[1])
            loop.run()
            bus.remove_signal_receiver(on_response, signal_name="Response")
            if result.get("response") != 0:
                raise RuntimeError(f"portal {method} failed with response {result.get('response')}")
            return request_path, result.get("results", {})

        _, results = call(
            "CreateSession",
            dbus.Dictionary({"handle_token": dbus.String("flow_session")}, signature="sv"),
            handle="flow_session",
        )
        session_handle = results["session_handle"]
        options = {}
        for key, value in build_select_sources_options(self.restore_token).items():
            if isinstance(value, bool):
                options[key] = dbus.Boolean(value)
            elif isinstance(value, int):
                options[key] = dbus.UInt32(value)
            else:
                options[key] = dbus.String(value)
        options["handle_token"] = dbus.String("flow_sources")
        call(
            "SelectSources",
            session_handle,
            dbus.Dictionary(options, signature="sv"),
            handle="flow_sources",
        )
        _, start_results = call(
            "Start",
            session_handle,
            "",
            dbus.Dictionary({"handle_token": dbus.String("flow_start")}, signature="sv"),
            handle="flow_start",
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

        remote = dbus.Interface(portal, "org.freedesktop.portal.ScreenCast")
        fd_obj = remote.OpenPipeWireRemote(session_handle, dbus.Dictionary({}, signature="sv"))
        fd = fd_obj.take() if hasattr(fd_obj, "take") else int(fd_obj)

        from flow.engine.graph import MonitorInfo

        size = props.get("size", (0, 0))
        position = props.get("position", (0, 0))
        monitor = MonitorInfo("portal", int(position[0]), int(position[1]), int(size[0]), int(size[1]))
        self._stream = PortalStream(int(node_id), monitor, fd, token)
        return self._stream
