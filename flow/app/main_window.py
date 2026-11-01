import threading

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from flow.app import theme
from flow.app.canvas.scene import CanvasScene
from flow.app.inspector import Inspector
from flow.app.log_panel import LogPanel
from flow.app.monitor_panel import MonitorPanel
from flow.app.palette import Palette
from flow.app.region_picker import RegionPicker
from flow.app.run_bar import RunBar
from flow.blocks.base import BlockEnv
from flow.engine.registry import BlockRegistry
from flow.persistence.config import AppConfig
from flow.regions.model import Region
from flow.runtime.kill_switch import KillSwitch
from flow.runtime.run_controller import RunController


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
        self._region_counter = 0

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
        self.pick_region_button = QPushButton("Pick region")
        self.status = QLabel("ready")
        self.status.setObjectName("Status")
        top_row.addWidget(title)
        top_row.addStretch(1)
        top_row.addWidget(self.status)
        top_row.addWidget(self.pick_region_button)
        root.addWidget(top)

        self.palette = Palette(registry)
        self.scene = CanvasScene()
        self.canvas = QGraphicsView(self.scene)
        self.canvas.setDragMode(QGraphicsView.RubberBandDrag)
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
        self.run_bar.started.connect(self._start_run)
        self.run_bar.stop_requested.connect(self.controller.stop)
        self.controller.step.connect(self._on_step)
        self.controller.finished.connect(self._on_finished)
        self.pick_region_button.clicked.connect(self._pick_region)

    # ---- canvas ----

    def _add_block(self, type: str) -> None:
        spec = self.registry.get(type)
        ports = spec.ports(None)
        item = self.scene.add_block(type, 40, 40, ports)
        item.config = spec.default_config()

    def _on_selection(self) -> None:
        selected = self.scene.selectedItems()
        if selected and hasattr(selected[0], "node_id"):
            self.inspector.set_regions(self.regions)
            self.inspector.set_node(self._node_for(selected[0].node_id))

    def _node_for(self, node_id: str):
        from flow.engine.graph import Node

        item = self.scene.node_items[node_id]
        return Node(item.node_id, item.type, item.pos().x(), item.pos().y(), dict(item.config), list(item.ports))

    # ---- regions ----

    def _ensure_platform(self):
        if self._platform is not None:
            return self._platform
        from flow.platform.factory import create_platform

        self._platform = create_platform(self.config)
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
        self._region_counter += 1
        region = Region(f"r{self._region_counter}", f"region {self._region_counter}", region.x, region.y, region.w, region.h)
        self.regions[region.id] = region
        self.inspector.set_regions(self.regions)
        self.monitor_panel.set_regions(self.regions)
        self.log_panel.append(f"region {region.id}: {region.x},{region.y} {region.w}x{region.h}")

    # ---- running ----

    def _start_run(self) -> None:
        if self.controller.is_running():
            return
        try:
            capture, input_backend = self._ensure_platform()
        except Exception as exc:
            self.log_panel.append(f"platform unavailable: {exc}")
            return
        monitor = capture.monitor()
        flow = self.scene.to_flow("untitled", monitor, self.regions)
        env = BlockEnv(capture, input_backend, self.regions, stop_flag=self.stop_flag)
        self.stop_flag.clear()
        if self.kill_switch is None:
            self.kill_switch = KillSwitch(self.config.kill_key, self.stop_flag)
            self.kill_switch.start()
        self.run_bar.set_running(True)
        self.log_panel.append("run started")
        self.controller.start(flow, self.registry, env, dry_run=self.run_bar.dry_run.isChecked())

    def _on_step(self, node_id: str, port: str, text: str) -> None:
        self.log_panel.append(f"{node_id} -> {port}  {text[:60]}")

    def _on_finished(self, result) -> None:
        self.run_bar.set_running(False)
        message = f"run {result.status} after {result.steps} steps"
        if result.error:
            message += f": {result.error}"
        self.log_panel.append(message)
        self.status.setText(result.status)

    def show_status(self, text: str) -> None:
        self.status.setText(text)

    def closeEvent(self, event) -> None:
        self.stop_flag.set()
        if self.kill_switch is not None:
            self.kill_switch.stop()
        if self._platform is not None:
            try:
                capture, input_backend = self._platform
                capture.close()
                input_backend.close()
            except Exception:
                pass
        super().closeEvent(event)
