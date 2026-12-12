import threading
from types import SimpleNamespace

from flow.runtime.hotkeys import is_key_down


def test_is_key_down():
    event = lambda value: SimpleNamespace(type=1, code=88, value=value)
    assert is_key_down(event(1), 88) is True
    assert is_key_down(event(2), 88) is False
    assert is_key_down(event(0), 88) is False
    assert is_key_down(event(1), 87) is False


def test_global_hotkeys_signals_connect(qapp):
    from flow.runtime.hotkeys import GlobalHotkeys

    hotkeys = GlobalHotkeys("F5", "F12", threading.Event(), devices=[])
    hotkeys.toggle.connect(lambda: None)
    hotkeys.stop.connect(lambda: None)
