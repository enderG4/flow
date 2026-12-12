from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from flow.app import theme
from flow.engine.graph import Node
from flow.engine.registry import BlockRegistry
from flow.regions.model import Region

MODES = ["contains", "regex", "nonempty"]
PRESETS = ["auto", "single-line", "block", "light-on-dark", "raw"]
REGION_BLOCKS = ("read_text", "wait", "decide_image")
PORT_BLOCKS = ("decide", "decide_image")


class Inspector(QWidget):
    changed = Signal(str, dict)
    ports_changed = Signal(str, list)
    pick_region_requested = Signal(str)
    repick_region_requested = Signal(str, str)
    pick_point_requested = Signal(str)
    test_region_requested = Signal(str)
    region_changed = Signal(object)

    def __init__(self, registry: BlockRegistry) -> None:
        super().__init__()
        self.registry = registry
        self.node: Node | None = None
        self.regions: dict = {}
        self._widgets: dict[str, QWidget] = {}
        self._region_combo: QComboBox | None = None
        self._region_spins: dict[str, QSpinBox] = {}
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

    def refresh(self) -> None:
        if self.node is not None:
            self.set_node(self.node)

    def widget_for(self, key: str):
        return self._widgets.get(key)

    def set_node(self, node: Node | None) -> None:
        self.node = node
        self._region_combo = None
        self._region_spins.clear()
        while self._form.rowCount():
            self._form.removeRow(0)
        self._widgets.clear()
        if node is None:
            return
        self._title.setText(f"{node.type.upper()} · {node.id}")
        if node.type in PORT_BLOCKS:
            ports = QLineEdit(", ".join(node.ports))
            ports.textChanged.connect(
                lambda v: self.ports_changed.emit(node.id, [p.strip() for p in v.split(",") if p.strip()])
            )
            self._widgets["ports"] = ports
            self._form.addRow(QLabel("ports"), ports)

        region_block = node.type in REGION_BLOCKS and "region" in node.config
        if region_block:
            self._form.addRow(QLabel("region"), self._region_row(node))
        for key, value in node.config.items():
            if region_block and key == "region":
                continue
            widget = self._make_widget(key, value)
            self._widgets[key] = widget
            self._form.addRow(QLabel(key), widget)
            if key == "code":
                if node.type == "decide_image":
                    hint = QLabel(
                        "decide(ctx, image) · image is a BGR numpy array · np, re, math, time available"
                    )
                else:
                    hint = QLabel("ctx.text · ctx.vars · ctx.matches · ctx.region · ctx.timestamp · ctx.step")
                hint.setWordWrap(True)
                hint.setStyleSheet(f"color: {theme.DIM}; font-size: 9px;")
                self._form.addRow(hint)
                paste = QPushButton("Paste from clipboard")
                paste.clicked.connect(self._widgets["code"].paste)
                self._widgets["paste"] = paste
                self._form.addRow(paste)
            elif node.type == "key" and key == "key":
                hint = QLabel("evdev key name, e.g. w, a, s, d, space, shift, left, up")
                hint.setWordWrap(True)
                hint.setStyleSheet(f"color: {theme.DIM}; font-size: 9px;")
                self._form.addRow(hint)
            elif node.type == "decide_image" and key == "scale":
                hint = QLabel("image resolution percent passed to your function (100 = full size)")
                hint.setWordWrap(True)
                hint.setStyleSheet(f"color: {theme.DIM}; font-size: 9px;")
                self._form.addRow(hint)
        if region_block:
            self._form.addRow(QLabel("bounds"), self._bounds_row(node))
        if node.type == "click":
            self._form.addRow(QLabel("point"), self._point_row(node))

    def _region_row(self, node: Node) -> QWidget:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        combo = QComboBox()
        combo.addItems(list(self.regions.keys()))
        current = node.config.get("region")
        if current in self.regions:
            combo.setCurrentText(current)
        combo.currentTextChanged.connect(lambda value: self._select_region(node, value))
        self._widgets["region"] = combo
        self._region_combo = combo

        new_button = QPushButton("New")
        new_button.clicked.connect(lambda: self.pick_region_requested.emit(node.id))
        test_button = QPushButton("Test")
        test_button.clicked.connect(lambda: self.test_region_requested.emit(node.id))
        repick_button = QPushButton("Re-pick")
        repick_button.clicked.connect(
            lambda: self.repick_region_requested.emit(node.id, combo.currentText())
        )
        self._widgets["region_new"] = new_button
        self._widgets["region_test"] = test_button
        self._widgets["region_repick"] = repick_button
        row.addWidget(combo, 1)
        row.addWidget(new_button)
        row.addWidget(test_button)
        row.addWidget(repick_button)
        return host

    def _bounds_row(self, node: Node) -> QWidget:
        region = self.regions.get(node.config.get("region"))
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        for key in ("x", "y", "w", "h"):
            spin = QSpinBox()
            spin.setRange(0, 1_000_000)
            spin.setMaximumWidth(56)
            spin.setEnabled(region is not None)
            if region is not None:
                spin.setValue(int(getattr(region, key)))
            spin.valueChanged.connect(lambda value, k=key: self._update_region(k, value))
            self._widgets[f"region_{key}"] = spin
            self._region_spins[key] = spin
            row.addWidget(QLabel(key))
            row.addWidget(spin)
        return host

    def _point_row(self, node: Node) -> QWidget:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        button = QPushButton("Pick point")
        button.clicked.connect(lambda: self.pick_point_requested.emit(node.id))
        self._widgets["pick_point"] = button
        row.addWidget(button)
        row.addStretch(1)
        return host

    def _select_region(self, node: Node, region_id: str) -> None:
        node.config["region"] = region_id
        region = self.regions.get(region_id)
        for key, spin in self._region_spins.items():
            spin.setEnabled(region is not None)
            if region is not None:
                spin.blockSignals(True)
                spin.setValue(int(getattr(region, key)))
                spin.blockSignals(False)
        self._emit("region", region_id)

    def _update_region(self, key: str, value: int) -> None:
        if self.node is None:
            return
        region_id = self.node.config.get("region")
        region = self.regions.get(region_id)
        if region is None:
            return
        data = region.to_dict()
        data[key] = int(value)
        updated = Region.from_dict(data)
        self.regions[region_id] = updated
        self.region_changed.emit(updated)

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
            editor.setLineWrapMode(QPlainTextEdit.NoWrap)
            editor.setMinimumHeight(140)
            editor.setTabStopDistance(editor.fontMetrics().horizontalAdvance(" ") * 4)
            shortcut = QShortcut(QKeySequence("Ctrl+Shift+V"), editor)
            shortcut.activated.connect(editor.paste)
            editor.textChanged.connect(lambda: self._emit(key, editor.toPlainText()))
            return editor
        if isinstance(value, int) and not isinstance(value, bool):
            spin = QSpinBox()
            if key == "scale":
                spin.setRange(1, 100)
            elif key == "times":
                spin.setRange(1, 10_000_000)
            else:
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
