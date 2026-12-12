from PySide6.QtWidgets import QApplication, QComboBox

from flow.app.inspector import Inspector
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.read_text import ReadTextBlock
from flow.engine.graph import Node
from flow.engine.registry import BlockRegistry
from flow.regions.model import Region


def test_inspector_builds_click_fields(qapp):
    reg = BlockRegistry()
    reg.register(ClickBlock())
    node = Node("c", "click", 0, 0, ClickBlock().default_config(), ["out", "error"])
    insp = Inspector(reg)
    insp.set_node(node)
    assert insp.widget_for("x") is not None and insp.widget_for("y") is not None


def read_text_node() -> Node:
    return Node("r", "read_text", 0, 0, {"region": "r1", "preset": "auto"}, ["out", "error"])


def test_inspector_region_controls(qapp):
    reg = BlockRegistry()
    reg.register(ReadTextBlock())
    insp = Inspector(reg)
    insp.set_regions({"r1": Region("r1", "box", 1, 2, 3, 4)})
    insp.set_node(read_text_node())
    assert isinstance(insp.widget_for("region"), QComboBox)
    assert insp.widget_for("region_new") is not None
    assert insp.widget_for("region_repick") is not None
    assert insp.widget_for("region_x").value() == 1
    assert insp.widget_for("region_w").value() == 3


def test_inspector_new_region_emits(qapp):
    reg = BlockRegistry()
    reg.register(ReadTextBlock())
    insp = Inspector(reg)
    insp.set_regions({"r1": Region("r1", "box", 1, 2, 3, 4)})
    insp.set_node(read_text_node())
    got: list[str] = []
    insp.pick_region_requested.connect(got.append)
    insp.widget_for("region_new").click()
    assert got == ["r"]


def test_inspector_repick_emits_region_id(qapp):
    reg = BlockRegistry()
    reg.register(ReadTextBlock())
    insp = Inspector(reg)
    insp.set_regions({"r1": Region("r1", "box", 1, 2, 3, 4)})
    insp.set_node(read_text_node())
    got: list[tuple[str, str]] = []
    insp.repick_region_requested.connect(lambda n, r: got.append((n, r)))
    insp.widget_for("region_repick").click()
    assert got == [("r", "r1")]


def test_inspector_bounds_edit_updates_region(qapp):
    reg = BlockRegistry()
    reg.register(ReadTextBlock())
    insp = Inspector(reg)
    insp.set_regions({"r1": Region("r1", "box", 1, 2, 3, 4)})
    insp.set_node(read_text_node())
    changed: list[Region] = []
    insp.region_changed.connect(changed.append)
    insp.widget_for("region_x").setValue(42)
    assert insp.regions["r1"].x == 42
    assert changed and changed[0].x == 42


def test_inspector_test_region_emits(qapp):
    reg = BlockRegistry()
    reg.register(ReadTextBlock())
    insp = Inspector(reg)
    insp.set_regions({"r1": Region("r1", "box", 1, 2, 3, 4)})
    insp.set_node(read_text_node())
    got: list[str] = []
    insp.test_region_requested.connect(got.append)
    insp.widget_for("region_test").click()
    assert got == ["r"]


def test_inspector_pick_point_emits(qapp):
    reg = BlockRegistry()
    reg.register(ClickBlock())
    node = Node("c", "click", 0, 0, ClickBlock().default_config(), ["out", "error"])
    insp = Inspector(reg)
    insp.set_node(node)
    got: list[str] = []
    insp.pick_point_requested.connect(got.append)
    insp.widget_for("pick_point").click()
    assert got == ["c"]


def test_inspector_code_tab_is_four_spaces(qapp):
    reg = BlockRegistry()
    reg.register(DecideBlock())
    node = Node("d", "decide", 0, 0, DecideBlock().default_config(), ["accept", "error"])
    insp = Inspector(reg)
    insp.set_node(node)
    editor = insp.widget_for("code")
    assert 0 < editor.tabStopDistance() < 40


def test_inspector_paste_button(qapp):
    reg = BlockRegistry()
    reg.register(DecideBlock())
    node = Node("d", "decide", 0, 0, DecideBlock().default_config(), ["accept", "error"])
    insp = Inspector(reg)
    insp.set_node(node)
    QApplication.clipboard().setText("PASTED TEXT")
    insp.widget_for("paste").click()
    assert "PASTED TEXT" in insp.widget_for("code").toPlainText()
