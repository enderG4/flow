import numpy as np

from flow.engine.graph import MonitorInfo
from flow.platform.wayland.capture_portal import PortalCapture
from flow.platform.wayland.portal_session import (
    build_create_session_options,
    build_select_sources_options,
    new_token,
    stream_props_to_monitor,
)
from flow.regions.model import Region


def test_create_session_options_include_session_handle_token():
    opts = build_create_session_options("h1", "s1")
    assert opts == {"handle_token": "h1", "session_handle_token": "s1"}


def test_tokens_are_unique_and_path_safe():
    first, second = new_token("flow"), new_token("flow")
    assert first != second
    assert first.replace("_", "").isalnum()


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


def test_select_options_ask_to_persist():
    assert build_select_sources_options(None)["persist_mode"] == 2


def test_capture_close_stops_pipeline():
    class FakePipeline:
        def __init__(self):
            self.state = None

        def set_state(self, state):
            self.state = state

    pipeline = FakePipeline()

    def supplier():
        raise RuntimeError("no frame")

    supplier._pipeline = pipeline
    PortalCapture(supplier, MonitorInfo("m", 0, 0, 10, 10)).close()
    assert pipeline.state == 4


def test_capture_rebuilds_once():
    calls = {"n": 0}
    state = {"ok": False}

    def supplier():
        if not state["ok"]:
            raise RuntimeError("stale pipeline")
        return np.zeros((10, 10, 3), dtype=np.uint8)

    def rebuild():
        state["ok"] = True
        calls["n"] += 1

    cap = PortalCapture(supplier, MonitorInfo("m", 0, 0, 10, 10), rebuild=rebuild)
    assert cap.grab(Region("r", "n", 0, 0, 4, 4)).shape == (4, 4, 3)
    assert calls["n"] == 1
