from PySide6.QtWidgets import QLabel

from flow.app.canvas.scene import CanvasScene, find_port_at
from flow.app.main_window import MainWindow, run_countdown
from flow.app.palette import Palette
from flow.app.region_picker import overlay_to_region
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.read_text import ReadTextBlock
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
    for block in (StartBlock(), ReadTextBlock(), WaitBlock(), DecideBlock(), ClickBlock(), ExitBlock()):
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
