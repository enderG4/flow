import numpy as np

from flow.engine.graph import MonitorInfo
from flow.platform.wayland.capture_portal import PortalCapture
from flow.platform.wayland.portal_session import build_select_sources_options, stream_props_to_monitor
from flow.regions.model import Region


def test_select_options_include_token_only_when_set():
    assert "restore_token" not in build_select_sources_options(None)
    assert build_select_sources_options("tok")["restore_token"] == "tok"
    assert build_select_sources_options(None)["types"] == 1


def test_stream_props_to_monitor():
    m = stream_props_to_monitor("DP-2", {"position": (1920, 0), "size": (1920, 1080)})
    assert m == MonitorInfo("DP-2", 1920, 0, 1920, 1080)


def test_capture_crops():
    frame = np.arange(100 * 200 * 3, dtype=np.uint8).reshape(100, 200, 3)
    cap = PortalCapture(lambda: frame, MonitorInfo("m", 0, 0, 200, 100))
    assert cap.grab(Region("r", "n", 5, 6, 10, 20)).shape == (20, 10, 3)
