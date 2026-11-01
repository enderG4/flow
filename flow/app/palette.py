from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from flow.app import theme
from flow.engine.registry import BlockRegistry

GROUPS = {
    "start": "Source",
    "read_text": "Source",
    "wait": "Logic",
    "decide": "Logic",
    "click": "Action",
    "exit": "Action",
}


class Palette(QWidget):
    block_activated = Signal(str)

    def __init__(self, registry: BlockRegistry) -> None:
        super().__init__()
        self.registry = registry
        self.lists: dict[str, QListWidget] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.search = QLineEdit()
        self.search.setPlaceholderText("search blocks")
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)

        for group in ("Source", "Logic", "Action"):
            label = QLabel(group.upper())
            label.setStyleSheet(f"color: {theme.DIM}; font-size: 9px; letter-spacing: 1px;")
            layout.addWidget(label)
            widget = QListWidget()
            widget.setMaximumHeight(110)
            widget.itemActivated.connect(self._activate)
            widget.itemClicked.connect(self._activate)
            self.lists[group] = widget
            layout.addWidget(widget)

        layout.addStretch(1)
        self._populate()

    def _populate(self) -> None:
        for spec in self.registry.all():
            group = GROUPS.get(spec.type)
            if group is None or group not in self.lists:
                continue
            item = QListWidgetItem(f"{spec.label}  —  {spec.description}")
            item.setData(0x0100, spec.type)
            self.lists[group].addItem(item)

    def all_types(self) -> list[str]:
        out: list[str] = []
        for widget in self.lists.values():
            for i in range(widget.count()):
                out.append(widget.item(i).data(0x0100))
        return out

    def _filter(self, text: str) -> None:
        text = text.lower()
        for widget in self.lists.values():
            for i in range(widget.count()):
                item = widget.item(i)
                item.setHidden(bool(text) and text not in item.text().lower())

    def _activate(self, item: QListWidgetItem) -> None:
        self.block_activated.emit(item.data(0x0100))
