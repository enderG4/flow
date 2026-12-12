import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from flow.app.canvas.scene import CanvasScene, find_port_at
from flow.app.main_window import MainWindow, run_countdown
from flow.app.monitor_panel import MonitorPanel
from flow.app.palette import Palette
from flow.app.region_picker import overlay_to_region
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.decide_image import DecideImageBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.key import KeyBlock
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.sleep import SleepBlock
from flow.blocks.start import StartBlock
from flow.blocks.wait import WaitBlock
from flow.engine.graph import MonitorInfo
from flow.engine.registry import BlockRegistry
from flow.persistence.config import AppConfig
from flow.platform.fake import FakeCapture, RecordingInput
from flow.regions.model import Region
from tests.helpers import render_text


def registry_all() -> BlockRegistry:
    reg = BlockRegistry()
    for block in (
        StartBlock(),
        ReadTextBlock(),
        WaitBlock(),
        SleepBlock(),
        DecideBlock(),
        DecideImageBlock(),
        ClickBlock(),
        KeyBlock(),
        ExitBlock(),
    ):
        reg.register(block)
    return reg


def test_palette_lists_every_block(qapp):
    reg = registry_all()
    assert set(Palette(reg).all_types()) == {spec.type for spec in reg.all()}


def test_inspector_edits_reach_canvas(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("click")
    item = w.scene.node_items["n1"]
    w.scene.clearSelection()
    item.setSelected(True)
    w.inspector.widget_for("x").setValue(777)
    assert item.config["x"] == 777
    flow = w.scene.to_flow("t", MonitorInfo("m", 0, 0, 10, 10), {})
    assert flow.nodes["n1"].config["x"] == 777


def test_decide_ports_field_updates_node(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("decide")
    item = w.scene.node_items["n1"]
    w.scene.clearSelection()
    item.setSelected(True)
    w.inspector.widget_for("ports").setText("a, b, error")
    assert item.ports == ["a", "b", "error"]


def test_inspector_supports_image_decide(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("decide_image")
    item = w.scene.node_items["n1"]
    w.scene.clearSelection()
    item.setSelected(True)
    for key in ("ports", "region", "scale", "code"):
        assert w.inspector.widget_for(key) is not None
    w.inspector.widget_for("scale").setValue(25)
    assert item.config["scale"] == 25
    w.inspector.widget_for("ports").setText("left, right, error")
    assert item.ports == ["left", "right", "error"]


def test_inspector_supports_key_node(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("key")
    item = w.scene.node_items["n1"]
    w.scene.clearSelection()
    item.setSelected(True)
    for key in ("key", "times", "hold_ms", "interval_ms"):
        assert w.inspector.widget_for(key) is not None
    assert w.inspector.widget_for("times").minimum() == 1
    w.inspector.widget_for("times").setValue(5)
    assert item.config["times"] == 5


def test_find_port_at(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    assert find_port_at(scene, a.port_anchor("out")) == (a, "out")


def test_save_open_roundtrip(qapp, tmp_path):
    w = MainWindow(registry_all(), AppConfig())
    a = w.scene.add_block("start", 0, 0)
    b = w.scene.add_block("exit", 200, 0)
    w.scene.connect_nodes(a, "out", b)
    path = tmp_path / "f.json"
    w.save_to(path)

    w2 = MainWindow(registry_all(), AppConfig())
    warnings = w2.open_from(path)
    assert len(w2.scene.node_items) == 2
    assert len(w2.scene.edge_items) == 1
    assert isinstance(warnings, list)


def test_monitor_poll_updates_panel(qapp):
    w = MainWindow(registry_all(), AppConfig())
    frame = render_text("HELLO")
    w._platform = (FakeCapture(frame, MonitorInfo("m", 0, 0, 400, 80)), RecordingInput())
    w.regions = {"r1": Region("r1", "box", 0, 0, 400, 80)}
    w.monitor_panel.set_regions(w.regions)
    w._poll_regions()
    assert "HELLO" in w.monitor_panel.table.item(0, 1).text().upper()


def test_stop_cancels_countdown(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w.countdown_seconds = 3
    w._start_run()
    assert w._countdown_timer is not None
    assert not w.controller.is_running()
    w._stop_run()
    assert w._countdown_timer is None
    assert w.stop_flag.is_set()
    assert w.run_bar.start_button.isEnabled()


def test_do_start_honors_stop_flag(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w.stop_flag.set()
    w._do_start()
    assert not w.controller.is_running()
    assert w.run_bar.start_button.isEnabled()


def test_test_region_logs_ocr(qapp, monkeypatch):
    class FakeDialog:
        def __init__(self, *args, **kwargs):
            pass

        def exec(self):
            return 0

    monkeypatch.setattr("flow.app.main_window.OcrPreview", FakeDialog)
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("read_text")
    item = w.scene.node_items["n1"]
    item.config.update(region="r1", preset="single-line", psm=None)
    w.regions = {"r1": Region("r1", "box", 0, 0, 400, 80)}
    w._platform = (FakeCapture(render_text("HELLO"), MonitorInfo("m", 0, 0, 400, 80)), RecordingInput())
    w._test_region("n1")
    log = w.log_panel.view.toPlainText()
    assert "test ocr r1" in log
    assert "HELLO" in log.upper()


def test_debug_toggle_gates_log_emission(qapp, monkeypatch):
    monkeypatch.setattr("flow.app.main_window.save_config", lambda cfg, path: None)
    w = MainWindow(registry_all(), AppConfig())
    got: list[str] = []
    w.controller.log.connect(got.append)
    w.run_bar.debug.setChecked(True)
    assert w._debug_enabled is True
    w._debug_line("hello")
    assert got == ["[debug] hello"]
    w.run_bar.debug.setChecked(False)
    w._debug_line("silent")
    assert got == ["[debug] hello"]


def test_debug_poll_logs_capture(qapp, monkeypatch):
    monkeypatch.setattr("flow.app.main_window.save_config", lambda cfg, path: None)
    w = MainWindow(registry_all(), AppConfig(debug=True))
    w.run_bar.debug.setChecked(True)
    w._platform = (FakeCapture(render_text("HELLO"), MonitorInfo("m", 0, 0, 400, 80)), RecordingInput())
    w.regions = {"r1": Region("r1", "box", 0, 0, 400, 80)}
    w.monitor_panel.set_regions(w.regions)
    w._poll_regions()
    assert "[debug] capture r1" in w.log_panel.view.toPlainText()


def test_monitor_preview_shows_capture(qapp):
    panel = MonitorPanel()
    panel.set_regions({"r1": Region("r1", "box", 0, 0, 10, 10)})
    panel.update_preview("r1", np.zeros((10, 10, 3), np.uint8))
    item = panel.table.item(0, 2)
    assert item is not None and not item.icon().isNull()


def test_node_error_flag(qapp):
    scene = CanvasScene()
    a = scene.add_block("start", 0, 0)
    scene.set_node_error(a.node_id, True)
    assert a.error is True
    scene.clear_errors()
    assert a.error is False


def test_countdown_immediate(qapp):
    done = []
    run_countdown(QLabel(), 0, lambda: done.append(1))
    assert done == [1]


def test_overlay_to_region():
    m = MonitorInfo("m", 1920, 0, 100, 80)
    r = overlay_to_region(m, 10, 20, 40, 60, 100, 80)
    assert (r.x, r.y, r.w, r.h) == (10, 20, 30, 40)

    m2 = MonitorInfo("m", 0, 0, 200, 160)
    r2 = overlay_to_region(m2, 10, 20, 40, 60, 100, 80)
    assert (r2.x, r2.y, r2.w, r2.h) == (20, 40, 60, 80)


def test_pick_new_region_wires_node(qapp, monkeypatch):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("read_text")
    item = w.scene.node_items["n1"]

    class FakePicker:
        def __init__(self, capture):
            pass

        def pick_region(self, parent=None):
            return Region("picked", "picked", 5, 6, 7, 8)

    monkeypatch.setattr("flow.app.main_window.RegionPicker", FakePicker)
    w._platform = (FakeCapture(np.zeros((10, 10, 3), np.uint8), MonitorInfo("m", 0, 0, 10, 10)), RecordingInput())
    w._pick_new_region("n1")

    assert item.config["region"] == "r1"
    assert w.regions["r1"] == Region("r1", "region r1", 5, 6, 7, 8)


def test_repick_region_keeps_id(qapp, monkeypatch):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("read_text")
    item = w.scene.node_items["n1"]
    w.regions["r1"] = Region("r1", "box", 1, 2, 3, 4)
    item.config["region"] = "r1"

    class FakePicker:
        def __init__(self, capture):
            pass

        def pick_region(self, parent=None):
            return Region("picked", "picked", 10, 20, 30, 40)

    monkeypatch.setattr("flow.app.main_window.RegionPicker", FakePicker)
    w._platform = (FakeCapture(np.zeros((10, 10, 3), np.uint8), MonitorInfo("m", 0, 0, 10, 10)), RecordingInput())
    w._repick_region("n1", "r1")

    assert w.regions["r1"] == Region("r1", "box", 10, 20, 30, 40)
    assert "r2" not in w.regions


def test_pick_point_wires_click_node(qapp, monkeypatch):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("click")
    item = w.scene.node_items["n1"]

    class FakePicker:
        def __init__(self, capture):
            pass

        def pick_point(self, parent=None):
            return (111, 222)

    monkeypatch.setattr("flow.app.main_window.RegionPicker", FakePicker)
    w._platform = (FakeCapture(np.zeros((10, 10, 3), np.uint8), MonitorInfo("m", 0, 0, 10, 10)), RecordingInput())
    w._pick_point("n1")

    assert (item.config["x"], item.config["y"]) == (111, 222)


def test_active_node_highlight(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("click")
    item = w.scene.node_items["n1"]
    w._on_active("n1")
    assert item.active is True
    w._on_active("")
    assert item.active is False


def test_do_start_failure_resets_ui(qapp, monkeypatch):
    w = MainWindow(registry_all(), AppConfig())
    w.run_bar.set_running(True)

    def boom(config):
        raise RuntimeError("boom")

    monkeypatch.setattr("flow.platform.factory.create_platform", boom)
    w.stop_flag.clear()
    w._do_start()
    assert w.run_bar.start_button.isEnabled()
    assert "could not start run" in w.log_panel.view.toPlainText()


def test_add_block_places_right_of_selection(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w._add_block("start")
    first = w.scene.node_items["n1"]
    w._add_block("click")
    second = w.scene.node_items["n2"]
    assert second.pos().x() > first.pos().x() + first.width()


def test_toggle_starts_immediately(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w.countdown_seconds = 3
    calls = []
    w._do_start = lambda: calls.append(True)
    w._toggle_run()
    assert calls == [True]
    assert w._countdown_timer is None
    w._stop_run()


def test_start_button_arms_countdown(qapp):
    w = MainWindow(registry_all(), AppConfig())
    w.countdown_seconds = 3
    calls = []
    w._do_start = lambda: calls.append(True)
    w._start_run()
    assert calls == []
    assert w._countdown_timer is not None
    w._stop_run()



def test_finished_clears_stop_flag(qapp):
    from types import SimpleNamespace

    w = MainWindow(registry_all(), AppConfig())
    w.stop_flag.set()
    w._on_finished(SimpleNamespace(status="stopped", steps=0, error=None, node_id=None))
    assert w.stop_flag.is_set() is False


def test_local_path_accepts_file_urls(qapp):
    assert MainWindow._local_path("file:///home/enica/Desktop/pickaxe.json") == "/home/enica/Desktop/pickaxe.json"
    assert MainWindow._local_path("/tmp/x.json") == "/tmp/x.json"
