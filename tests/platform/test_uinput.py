import pytest
from evdev import ecodes as e

from flow.engine.graph import MonitorInfo
from flow.platform.wayland.input_uinput import abs_coords, key_code


def test_abs_coords_offsets_and_clamps():
    m = MonitorInfo("m", 1920, 0, 1920, 1080)
    assert abs_coords(10, 20, m) == (1930, 20)
    assert abs_coords(-5, 5000, m) == (1920, 1079)


def test_key_code_supports_advertised_keys():
    assert key_code("w") == e.KEY_W
    assert key_code("space") == e.KEY_SPACE


def test_key_code_resolves_aliases():
    assert key_code("shift") == e.KEY_LEFTSHIFT
    assert key_code("ctrl") == e.KEY_LEFTCTRL


def test_key_code_rejects_keys_the_device_did_not_advertise():
    with pytest.raises(ValueError):
        key_code("f13")
    with pytest.raises(ValueError):
        key_code("bogus")
