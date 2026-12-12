from PySide6.QtWidgets import QListView

from flow.app.icons import block_icon, block_pixmap
from flow.app.palette import Palette
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.decide_image import DecideImageBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.key import KeyBlock
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.sleep import SleepBlock
from flow.blocks.start import StartBlock
from flow.blocks.wait import WaitBlock
from flow.engine.registry import BlockRegistry

NODE_TYPES = [
    "start",
    "read_text",
    "wait",
    "sleep",
    "decide",
    "decide_image",
    "click",
    "key",
    "exit",
]


def registry() -> BlockRegistry:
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


def test_every_node_type_has_an_icon(qapp):
    for node_type in NODE_TYPES:
        assert not block_icon(node_type).isNull()


def test_unknown_node_type_has_a_fallback_icon(qapp):
    assert not block_icon("mystery").isNull()


def test_icons_are_distinct_per_node_type(qapp):
    images = [block_pixmap(node_type, 18).toImage() for node_type in NODE_TYPES]
    fingerprints = {bytes(image.constBits()) for image in images}
    assert len(fingerprints) == len(NODE_TYPES)


def test_palette_arranges_blocks_in_an_icon_grid(qapp):
    palette = Palette(registry())
    assert palette.list.viewMode() == QListView.ViewMode.IconMode
    grid = palette.list.gridSize()
    assert grid.width() > 0 and grid.height() > 0
    assert palette.list.count() == len(NODE_TYPES)
    for index in range(palette.list.count()):
        assert not palette.list.item(index).icon().isNull()


def test_palette_grid_labels_fit_inside_tiles(qapp):
    from PySide6.QtGui import QFontMetrics

    palette = Palette(registry())
    palette.resize(200, 700)
    palette.show()
    qapp.processEvents()
    metrics = QFontMetrics(palette.list.font())
    for index in range(palette.list.count()):
        item = palette.list.item(index)
        tile = palette.list.visualItemRect(item)
        assert metrics.horizontalAdvance(item.text()) <= tile.width() - 6


def test_palette_search_filters_grid_items(qapp):
    palette = Palette(registry())
    palette.search.setText("key")
    visible = [
        palette.list.item(index).text()
        for index in range(palette.list.count())
        if not palette.list.item(index).isHidden()
    ]
    assert visible == ["Key"]


def test_palette_search_matches_block_descriptions(qapp):
    palette = Palette(registry())
    palette.search.setText("ocr")
    visible = [
        palette.list.item(index).text()
        for index in range(palette.list.count())
        if not palette.list.item(index).isHidden()
    ]
    assert visible == ["Read Text"]
