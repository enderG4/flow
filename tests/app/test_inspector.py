from flow.app.inspector import Inspector
from flow.blocks.click import ClickBlock
from flow.engine.graph import Node
from flow.engine.registry import BlockRegistry


def test_inspector_builds_click_fields(qapp):
    reg = BlockRegistry()
    reg.register(ClickBlock())
    node = Node("c", "click", 0, 0, ClickBlock().default_config(), ["out", "error"])
    insp = Inspector(reg)
    insp.set_node(node)
    assert insp.widget_for("x") is not None and insp.widget_for("y") is not None
