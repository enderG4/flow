from flow.engine.graph import MonitorInfo
from flow.platform.wayland.input_uinput import abs_coords


def test_abs_coords_offsets_and_clamps():
    m = MonitorInfo("m", 1920, 0, 1920, 1080)
    assert abs_coords(10, 20, m) == (1930, 20)
    assert abs_coords(-5, 5000, m) == (1920, 1079)
