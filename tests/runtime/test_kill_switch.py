from types import SimpleNamespace

from flow.runtime.kill_switch import is_kill_event


def test_is_kill_event():
    ev = lambda t, c, v: SimpleNamespace(type=t, code=c, value=v)
    assert is_kill_event(ev(1, 88, 1), 88) is True
    assert is_kill_event(ev(1, 88, 0), 88) is False
    assert is_kill_event(ev(1, 87, 1), 88) is False
