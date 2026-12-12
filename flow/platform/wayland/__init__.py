def attach_dbus_mainloop() -> None:
    """Attach the GLib main loop before the first shared dbus.SessionBus()."""
    try:
        import dbus.mainloop.glib

        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    except Exception:
        pass
