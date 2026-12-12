import pytest

from flow.platform.factory import create_platform, detect_platform


def test_detect_platform():
    assert detect_platform({"XDG_SESSION_TYPE": "wayland"}) == "wayland"
    assert detect_platform({"DISPLAY": ":0"}) == "x11"
    assert detect_platform({}) == "unsupported"


def test_x11_is_not_implemented():
    with pytest.raises(NotImplementedError):
        create_platform(backend="x11")


def test_attach_dbus_mainloop_sets_default():
    pytest.importorskip("gi")
    import dbus

    from flow.platform.wayland import attach_dbus_mainloop

    attach_dbus_mainloop()
    assert dbus.get_default_main_loop() is not None
