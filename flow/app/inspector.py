from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from flow.app import theme
from flow.engine.graph import Node
from flow.engine.registry import BlockRegistry

MODES = ["contains", "regex", "nonempty"]
PRESETS = ["auto", "single-line", "block", "light-on-dark"]


class Inspector(QWidget):
    changed = Signal(str, dict)
    ports_changed = Signal(str, list)

    def __init__(self, registry: BlockRegistry) -> None:
        super().__init__()
        self.registry = registry
        self.node: Node | None = None
        self.regions: dict = {}
        self._widgets: dict[str, QWidget] = {}
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._title = QLabel("INSPECT")
        self._title.setStyleSheet(f"color: {theme.DIM}; font-size: 9px; letter-spacing: 1px;")
        self._layout.addWidget(self._title)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._host = QWidget()
        self._form = QFormLayout(self._host)
        self._scroll.setWidget(self._host)
        self._layout.addWidget(self._scroll, 1)

    def set_regions(self, regions: dict) -> None:
        self.regions = regions
        if self.node is not None:
            self.set_node(self.node)

    def widget_for(self, key: str):
        return self._widgets.get(key)

    def set_node(self, node: Node | None) -> None:
        self.node = node
        while self._form.rowCount():
            self._form.removeRow(0)
        self._widgets.clear()
        if node is None:
            return
        self._title.setText(f"{node.type.upper()} · {node.id}")
        if node.type == "decide":
            ports = QLineEdit(", ".join(node.ports))
            ports.textChanged.connect(
                lambda v: self.ports_changed.emit(node.id, [p.strip() for p in v.split(",") if p.strip()])
            )
            self._widgets["ports"] = ports
            self._form.addRow(QLabel("ports"), ports)
        for key, value in node.config.items():
            widget = self._make_widget(key, value)
            self._widgets[key] = widget
            self._form.addRow(QLabel(key), widget)

    def _make_widget(self, key: str, value: Any) -> QWidget:
        if key == "region":
            combo = QComboBox()
            combo.addItems(list(self.regions.keys()))
            if value in self.regions:
                combo.setCurrentText(value)
            combo.currentTextChanged.connect(lambda v: self._emit(key, v))
            return combo
        if key == "mode":
            combo = QComboBox()
            combo.addItems(MODES)
            combo.setCurrentText(str(value))
            combo.currentTextChanged.connect(lambda v: self._emit(key, v))
            return combo
        if key == "preset":
            combo = QComboBox()
            combo.addItems(PRESETS)
            combo.setCurrentText(str(value))
            combo.currentTextChanged.connect(lambda v: self._emit(key, v))
            return combo
        if key == "case_sensitive":
            check = QCheckBox()
            check.setChecked(bool(value))
            check.toggled.connect(lambda v: self._emit(key, v))
            return check
        if key == "code":
            editor = QPlainTextEdit(str(value))
            editor.setStyleSheet(f"font-family: {theme.MONO_FONT}; font-size: 11px;")
            editor.setMinimumHeight(120)
            editor.textChanged.connect(lambda: self._emit(key, editor.toPlainText()))
            return editor
        if isinstance(value, int) and not isinstance(value, bool):
            spin = QSpinBox()
            spin.setRange(0, 10_000_000)
            spin.setValue(int(value))
            spin.valueChanged.connect(lambda v: self._emit(key, v))
            return spin
        line = QLineEdit(str(value) if value is not None else "")
        line.textChanged.connect(lambda v: self._emit(key, v))
        return line

    def _emit(self, key: str, value: Any) -> None:
        if self.node is not None:
            self.node.config[key] = value
            self.changed.emit(self.node.id, dict(self.node.config))
