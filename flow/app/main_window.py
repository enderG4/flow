import threading
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from flow.app import theme
from flow.app.canvas.scene import CanvasScene
from flow.app.canvas.view import CanvasView
from flow.app.inspector import Inspector
from flow.app.log_panel import LogPanel
from flow.app.monitor_panel import MonitorPanel
from flow.app.palette import Palette
from flow.app.region_picker import RegionPicker
from flow.app.run_bar import RunBar
from flow.blocks.base import BlockEnv
from flow.engine.graph import MonitorInfo
from flow.engine.registry import BlockRegistry
from flow.persistence.config import AppConfig
from flow.persistence.flow_io import load_flow, save_flow
from flow.regions.model import Region
from flow.runtime.kill_switch import KillSwitch
from flow.runtime.run_controller import RunController
from flow.vision.ocr import OcrOptions, read


def run_countdown(label: QLabel, seconds: int, on_done, interval_ms: int = 1000) -> None:
    if seconds <= 0:
        label.setText("")
        on_done()
        return
    state = {"left": seconds}
    label.setText(f"starting in {state['left']}…")
    timer = QTimer()
    timer.setInterval(interval_ms)

    def tick() -> None:
        state["left"] -= 1
        if state["left"] <= 0:
            timer.stop()
            label.setText("")
            on_done()
            return
        label.setText(f"starting in {state['left']}…")

    timer.timeout.connect(tick)
    timer.start()


class MainWindow(QMainWindow):
    def __init__(self, registry: BlockRegistry, config: AppConfig) -> None:
        super().__init__()
        self.registry = registry
        self.config = config
        self.regions: dict[str, Region] = {}
        self.stop_flag = threading.Event()
        self.controller = RunController()
        self.kill_switch: KillSwitch | None = None
        self._platform = None
        self._monitor: MonitorInfo | None = None
        self._dirty = False
        self.countdown_seconds = 3

        self.setWindowTitle("flow")
        self.resize(1280, 800)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top = QFrame()
        top.setObjectName("TopBar")
        top_row = QHBoxLayout(top)
        top_row.setContentsMargins(10, 6, 10, 6)
        title = QLabel("flow")
        title.setObjectName("Title")
        self.flow_name = QLineEdit("untitled")
        self.flow_name.setMaximumWidth(200)
        self.save_button = QPushButton("Save")
        self.open_button = QPushButton("Open")
        self.pick_region_button = QPushButton("Pick region")
        self.status = QLabel("ready")
        self.status.setObjectName("Status")
        top_row.addWidget(title)
        top_row.addWidget(self.flow_name)
        top_row.addWidget(self.save_button)
        top_row.addWidget(self.open_button)
        top_row.addWidget(self.pick_region_button)
        top_row.addStretch(1)
        top_row.addWidget(self.status)
        root.addWidget(top)

        self.palette = Palette(registry)
        self.scene = CanvasScene()
        self.canvas = CanvasView(self.scene)
        self.canvas.setBackgroundBrush(QColor(theme.BG))

        self.inspector = Inspector(registry)
        self.monitor_panel = MonitorPanel()
        self.log_panel = LogPanel()
        self.run_bar = RunBar()

        right = QWidget()
        right_col = QVBoxLayout(right)
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.addWidget(self.inspector, 2)
        right_col.addWidget(self.monitor_panel, 1)

        split = QSplitter(Qt.Horizontal)
        self.palette.setMinimumWidth(168)
        right.setMinimumWidth(280)
        split.addWidget(self.palette)
        split.addWidget(self.canvas)
        split.addWidget(right)
        split.setSizes([168, 760, 300])

        root.addWidget(split, 1)
        root.addWidget(self.run_bar)
        root.addWidget(self.log_panel)
        self.setCentralWidget(central)
        self.setStyleSheet(theme.STYLESHEET)

        self.palette.block_activated.connect(self._add_block)
        self.scene.selectionChanged.connect(self._on_selection)
        self.inspector.changed.connect(self._apply_config)
        self.inspector.ports_changed.connect(self._apply_ports)
        self.run_bar.started.connect(self._start_run)
        self.run_bar.stop_requested.connect(self._stop_run)
        self.controller.step.connect(self._on_step)
        self.controller.error.connect(self._on_run_error)
        self.controller.finished.connect(self._on_finished)
        self.pick_region_button.clicked.connect(self._pick_region)
        self.save_button.clicked.connect(self._save_dialog)
        self.open_button.clicked.connect(self._open_dialog)

        self._monitor_timer = QTimer(self)
        self._monitor_timer.setInterval(750)
        self._monitor_timer.timeout.connect(self._poll_regions)

        QShortcut(QKeySequence("Esc"), self, activated=self._stop_run)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self._toggle_run)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_dialog)
        QShortcut(QKeySequence("Delete"), self, activated=self._delete_selected)

    # ---- canvas ----

    def _add_block(self, type: str) -> None:
        spec = self.registry.get(type)
        ports = spec.ports(None)
        count = len(self.scene.node_items)
        item = self.scene.add_block(type, 40 + (count % 5) * 20, 40 + (count % 5) * 20, ports)
        item.config = spec.default_config()
        self._dirty = True

    def _on_selection(self) -> None:
        selected = self.scene.selectedItems()
        if selected and hasattr(selected[0], "node_id"):
            self.inspector.set_regions(self.regions)
            self.inspector.set_node(self._node_for(selected[0].node_id))

    def _node_for(self, node_id: str):
        from flow.engine.graph import Node

        item = self.scene.node_items[node_id]
        return Node(item.node_id, item.type, item.pos().x(), item.pos().y(), dict(item.config), list(item.ports))

    def _apply_config(self, node_id: str, config: dict) -> None:
        item = self.scene.node_items.get(node_id)
        if item is None:
            return
        item.config.update(config)
        item.update()
        self._dirty = True

    def _apply_ports(self, node_id: str, ports: list) -> None:
        item = self.scene.node_items.get(node_id)
        if item is None:
            return
        item.ports = list(ports)
        item.update()
        self._dirty = True

    def _delete_selected(self) -> None:
        for item in list(self.scene.selectedItems()):
            if hasattr(item, "node_id"):
                self.scene.remove_node(item)
                self._dirty = True

    # ---- persistence ----

    def _default_monitor(self) -> MonitorInfo:
        return self._monitor or MonitorInfo("unknown", 0, 0, 0, 0)

    def save_to(self, path) -> None:
        flow = self.scene.to_flow(self.flow_name.text() or "flow", self._default_monitor(), self.regions)
        path = Path(path)
        if path.parent and not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        save_flow(flow, path)
        self._dirty = False
        self.log_panel.append(f"saved {path}")

    def open_from(self, path) -> list[str]:
        flow, warnings = load_flow(Path(path), self._monitor)
        self.scene.set_flow(flow)
        self.regions = dict(flow.regions)
        self.inspector.set_regions(self.regions)
        self.monitor_panel.set_regions(self.regions)
        self.flow_name.setText(flow.name)
        self._monitor = flow.monitor
        self._dirty = False
        for warning in warnings:
            self.log_panel.append(warning)
        return warnings

    def _save_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save flow", f"flows/{self.flow_name.text()}.json", "*.json")
        if path:
            self.save_to(path)

    def _open_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open flow", "flows", "*.json")
        if path:
            self.open_from(path)

    # ---- regions ----

    def _ensure_platform(self):
        if self._platform is not None:
            return self._platform
        from flow.platform.factory import create_platform

        self._platform = create_platform(self.config)
        capture, _ = self._platform
        self._monitor = capture.monitor()
        self._monitor_timer.start()
        return self._platform

    def _pick_region(self) -> None:
        try:
            capture, _ = self._ensure_platform()
        except Exception as exc:
            self.log_panel.append(f"platform unavailable: {exc}")
            return
        region = RegionPicker(capture).pick_region(self)
        if region is None:
            return
        region_id = f"r{len(self.regions) + 1}"
        region = Region(region_id, f"region {region_id}", region.x, region.y, region.w, region.h)
        self.regions[region.id] = region
        self.inspector.set_regions(self.regions)
        self.monitor_panel.set_regions(self.regions)
        self._dirty = True
        self.log_panel.append(f"region {region.id}: {region.x},{region.y} {region.w}x{region.h}")

    def _poll_regions(self) -> None:
        if self._platform is None or self.controller.is_running():
            return
        capture, _ = self._platform
        opts = OcrOptions(preset=self.config.ocr_preset, psm=self.config.psm)
        for region_id, region in self.regions.items():
            try:
                text = read(capture.grab(region), opts)
            except Exception:
                continue
            self.monitor_panel.update_text(region_id, text)
        self.monitor_panel.tick()

    # ---- running ----

    def _toggle_run(self) -> None:
        if self.controller.is_running():
            self._stop_run()
        else:
            self._start_run()

    def _start_run(self) -> None:
        if self.controller.is_running():
            return
        self.run_bar.set_running(True)
        run_countdown(self.run_bar.countdown, self.countdown_seconds, self._do_start)

    def _do_start(self) -> None:
        try:
            capture, input_backend = self._ensure_platform()
        except Exception as exc:
            self.run_bar.set_running(False)
            self.log_panel.append(f"platform unavailable: {exc}")
            return
        flow = self.scene.to_flow(self.flow_name.text() or "flow", capture.monitor(), self.regions)
        self.scene.clear_errors()
        env = BlockEnv(capture, input_backend, self.regions, stop_flag=self.stop_flag)
        self.stop_flag.clear()
        if self.kill_switch is not None:
            self.kill_switch.stop()
        self.kill_switch = KillSwitch(self.config.kill_key, self.stop_flag)
        self.kill_switch.start()
        self.log_panel.append("run started")
        self.controller.start(flow, self.registry, env, dry_run=self.run_bar.dry_run.isChecked())

    def _stop_run(self) -> None:
        self.stop_flag.set()
        self.controller.stop()

    def _on_step(self, node_id: str, port: str, text: str) -> None:
        self.log_panel.append(f"{node_id} -> {port}  {text[:60]}")

    def _on_run_error(self, node_id: str, message: str) -> None:
        self.scene.set_node_error(node_id, True)
        self.log_panel.append(f"error {node_id}: {message}")

    def _on_finished(self, result) -> None:
        self.run_bar.set_running(False)
        message = f"run {result.status} after {result.steps} steps"
        if result.error:
            message += f": {result.error}"
            if result.node_id:
                self.scene.set_node_error(result.node_id, True)
        self.log_panel.append(message)
        self.status.setText(result.status)

    def show_status(self, text: str) -> None:
        self.status.setText(text)

    def closeEvent(self, event) -> None:
        self.stop_flag.set()
        if self.kill_switch is not None:
            self.kill_switch.stop()
        self.controller.stop()
        self.controller.wait(3000)
        self._monitor_timer.stop()
        if self._platform is not None:
            try:
                capture, input_backend = self._platform
                capture.close()
                input_backend.close()
            except Exception:
                pass
        if self._dirty and self.isVisible():
            answer = QMessageBox.question(
                self, "Unsaved flow", "Close without saving?", QMessageBox.Yes | QMessageBox.No
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        super().closeEvent(event)
