from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QLineEdit, QListView, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from flow.app import theme
from flow.app.icons import block_icon
from flow.engine.registry import BlockRegistry

PALETTE_ORDER = [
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


class Palette(QWidget):
    block_activated = Signal(str)

    def __init__(self, registry: BlockRegistry) -> None:
        super().__init__()
        self.registry = registry
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.search = QLineEdit()
        self.search.setPlaceholderText("search blocks")
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)

        self.list = QListWidget()
        self.list.setViewMode(QListView.ViewMode.IconMode)
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.setMovement(QListView.Movement.Static)
        self.list.setGridSize(QSize(84, 76))
        self.list.setIconSize(QSize(22, 22))
        self.list.setSpacing(2)
        self.list.setWordWrap(True)
        self.list.setUniformItemSizes(True)
        self.list.setStyleSheet(
            f"QListWidget {{ background: {theme.PANEL}; border: none; font-size: 9px; }}"
            f"QListWidget::item {{ color: {theme.TEXT}; padding: 4px 2px; border-radius: 4px; }}"
            f"QListWidget::item:hover {{ color: {theme.ACCENT}; }}"
            f"QListWidget::item:selected {{ background: {theme.PANEL_ALT}; color: {theme.ACCENT};"
            f" border: 1px solid {theme.BORDER_STRONG}; }}"
        )
        self.list.itemActivated.connect(self._activate)
        self.list.itemClicked.connect(self._activate)
        layout.addWidget(self.list, 1)

        self._populate()

    def _ordered(self):
        order = {block_type: index for index, block_type in enumerate(PALETTE_ORDER)}
        return sorted(
            self.registry.all(),
            key=lambda spec: (order.get(spec.type, len(order)), spec.label),
        )

    def _populate(self) -> None:
        for spec in self._ordered():
            item = QListWidgetItem(block_icon(spec.type, 22), spec.label)
            item.setData(0x0100, spec.type)
            item.setData(0x0101, f"{spec.label} {spec.description} {spec.type}".lower())
            item.setSizeHint(QSize(80, 72))
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            item.setToolTip(f"{spec.label} — {spec.description}")
            self.list.addItem(item)

    def all_types(self) -> list[str]:
        return [self.list.item(i).data(0x0100) for i in range(self.list.count())]

    def _filter(self, text: str) -> None:
        text = text.lower()
        for i in range(self.list.count()):
            item = self.list.item(i)
            searchable = item.data(0x0101) or item.text().lower()
            item.setHidden(bool(text) and text not in searchable)

    def _activate(self, item: QListWidgetItem) -> None:
        self.block_activated.emit(item.data(0x0100))
