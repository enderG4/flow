import threading
import time
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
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
from flow.app.canvas.edge_item import EdgeItem
from flow.app.canvas.node_item import NodeItem
from flow.app.canvas.scene import CanvasScene
from flow.app.canvas.view import CanvasView
from flow.app.inspector import Inspector
from flow.app.log_panel import LogPanel
from flow.app.monitor_panel import MonitorPanel
from flow.app.ocr_preview import CropPreview, OcrPreview
from flow.app.palette import Palette
from flow.app.region_picker import RegionPicker
from flow.app.run_bar import RunBar
from flow.blocks.base import BlockEnv
from flow.engine.graph import MonitorInfo
from flow.engine.registry import BlockRegistry
from flow.persistence.config import DEFAULT_CONFIG_PATH, AppConfig, save_config
from flow.persistence.flow_io import load_flow, save_flow
from flow.regions.model import Region
from flow.runtime.hotkeys import GlobalHotkeys
from flow.runtime.monitor_worker import MonitorWorker
from flow.runtime.run_controller import RunController
from flow.vision.ocr import OcrOptions, read, read_with_confidence
from flow.vision.preprocess import to_gray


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
        self._hotkeys: GlobalHotkeys | None = None
        self._platform = None
        self._monitor: MonitorInfo | None = None
        self._monitor_worker: MonitorWorker | None = None
        self._dirty = False
        self._ocr_errors: dict[str, str] = {}
        self._region_samples: dict[str, QPixmap] = {}
        self._region_frames: dict[str, object] = {}
        self._debug_enabled = bool(config.debug)
        self.countdown_seconds = max(0, int(self.config.countdown_s))
        self._countdown_timer: QTimer | None = None
        self._countdown_left = 0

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
        self.arrange_button = QPushButton("Arrange")
        self.status = QLabel("ready")
        self.status.setObjectName("Status")
        top_row.addWidget(title)
        top_row.addWidget(self.flow_name)
        top_row.addWidget(self.save_button)
        top_row.addWidget(self.open_button)
        top_row.addWidget(self.arrange_button)
        top_row.addStretch(1)
        top_row.addWidget(self.status)
        root.addWidget(top)

        self.palette = Palette(registry)
        self.scene = CanvasScene()
        self.canvas = CanvasView(self.scene)
        self.canvas.setBackgroundBrush(QColor(theme.BG))

        canvas_host = QWidget()
        canvas_col = QVBoxLayout(canvas_host)
        canvas_col.setContentsMargins(0, 0, 0, 0)
        canvas_col.setSpacing(0)
        self.canvas_hint = QLabel(
            "Drag an output socket onto a node to wire it  ·  wires are labelled with the signal  ·  hollow sockets are unwired"
        )
        self.canvas_hint.setObjectName("CanvasHint")
        canvas_col.addWidget(self.canvas_hint)
        canvas_col.addWidget(self.canvas, 1)

        self.inspector = Inspector(registry)
        self.monitor_panel = MonitorPanel()
        self.log_panel = LogPanel()
        self.run_bar = RunBar()
        self.run_bar.debug.setChecked(self._debug_enabled)
        self.monitor_panel.live.setChecked(bool(self.config.monitor_ocr))
        self.monitor_panel.live.toggled.connect(self._set_monitor_enabled)

        right = QWidget()
        right_col = QVBoxLayout(right)
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.addWidget(self.inspector, 2)
        right_col.addWidget(self.monitor_panel, 1)

        split = QSplitter(Qt.Horizontal)
        self.palette.setMinimumWidth(200)
        right.setMinimumWidth(280)
        split.addWidget(self.palette)
        split.addWidget(canvas_host)
        split.addWidget(right)
        split.setSizes([200, 740, 300])

        root.addWidget(split, 1)
        root.addWidget(self.run_bar)
        root.addWidget(self.log_panel)
        self.setCentralWidget(central)
        self.setStyleSheet(theme.STYLESHEET)

        self.palette.block_activated.connect(self._add_block)
        self.scene.selectionChanged.connect(self._on_selection)
        self.inspector.changed.connect(self._apply_config)
        self.inspector.ports_changed.connect(self._apply_ports)
        self.inspector.pick_region_requested.connect(self._pick_new_region)
        self.inspector.repick_region_requested.connect(self._repick_region)
        self.inspector.pick_point_requested.connect(self._pick_point)
        self.inspector.test_region_requested.connect(self._test_region)
        self.inspector.region_changed.connect(self._on_region_changed)
        self.run_bar.started.connect(self._start_run)
        self.run_bar.stop_requested.connect(self._stop_run)
        self.controller.active.connect(self._on_active)
        self.controller.step.connect(self._on_step)
        self.controller.log.connect(self._append_log)
        self.controller.error.connect(self._on_run_error)
        self.controller.finished.connect(self._on_finished)
        self.run_bar.debug.toggled.connect(self._set_debug)
        self.save_button.clicked.connect(self._save_dialog)
        self.open_button.clicked.connect(self._open_dialog)
        self.arrange_button.clicked.connect(self._arrange)

        self._shortcuts = [
            QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_dialog),
            QShortcut(QKeySequence("Delete"), self.canvas, activated=self._delete_selected),
        ]

        if QGuiApplication.platformName() != "offscreen":
            self._hotkeys = GlobalHotkeys(
                self.config.run_key, self.config.kill_key, self.stop_flag, parent=self
            )
            self._hotkeys.toggle.connect(self._toggle_run, Qt.QueuedConnection)
            self._hotkeys.stop.connect(self._stop_run, Qt.QueuedConnection)
            self._hotkeys.start()

    # ---- canvas ----

    def _add_block(self, type: str) -> None:
        spec = self.registry.get(type)
        ports = spec.ports(None)
        selected = [item for item in self.scene.selectedItems() if isinstance(item, NodeItem)]
        if selected:
            base = selected[0]
            x = base.pos().x() + base.width() + 80
            y = base.pos().y()
        elif self.scene.node_items:
            rightmost = max(
                self.scene.node_items.values(), key=lambda item: item.pos().x() + item.width()
            )
            x = rightmost.pos().x() + rightmost.width() + 80
            y = rightmost.pos().y()
        else:
            x, y = 40, 40
        item = self.scene.add_block(type, x, y, ports)
        item.config = spec.default_config()
        item.update()
        self.scene.clearSelection()
        item.setSelected(True)
        self._dirty = True
        self.canvas.focus_beyond_last()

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
            if isinstance(item, NodeItem):
                self.scene.remove_node(item)
                self._dirty = True
            elif isinstance(item, EdgeItem):
                self.scene.remove_edge(item)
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
        self._region_samples.clear()
        self._region_frames.clear()
        self._restart_monitor()
        self.canvas.focus_beyond_last()
        self.inspector.set_regions(self.regions)
        self.monitor_panel.set_regions(self.regions)
        self.flow_name.setText(flow.name)
        self._monitor = flow.monitor
        self._dirty = False
        for warning in warnings:
            self.log_panel.append(warning)
        return warnings

    @staticmethod
    def _local_path(path: str) -> str:
        from urllib.parse import unquote, urlparse

        if path.startswith("file:"):
            return unquote(urlparse(path).path)
        return path

    def _save_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save flow",
            f"flows/{self.flow_name.text()}.json",
            "*.json",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path:
            self.save_to(self._local_path(path))

    def _open_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open flow",
            "flows",
            "*.json",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if path:
            self.open_from(self._local_path(path))

    def _arrange(self) -> None:
        self.scene.auto_arrange()
        self._dirty = True
        self.canvas.focus_beyond_last()

    # ---- regions ----

    def _ensure_platform(self):
        if self._platform is not None:
            if self._monitor is None:
                capture, _ = self._platform
                self._monitor = capture.monitor()
            return self._platform
        from flow.platform.factory import create_platform

        self._platform = create_platform(self.config)
        capture, _ = self._platform
        self._monitor = capture.monitor()
        self.log_panel.append(f"capture: {type(capture).__name__} {self._monitor.width}x{self._monitor.height}")
        return self._platform

    def _next_region_id(self) -> str:
        index = 1
        while f"r{index}" in self.regions:
            index += 1
        return f"r{index}"

    def _picker(self):
        try:
            capture, _ = self._ensure_platform()
        except Exception as exc:
            self.log_panel.append(f"platform unavailable: {exc}")
            return None
        return RegionPicker(capture)

    def _pick_hidden(self, callback):
        self._stop_monitor()
        self.hide()
        QApplication.processEvents()
        time.sleep(0.7)
        QApplication.processEvents()
        try:
            return callback()
        finally:
            self.show()
            self.raise_()
            self.activateWindow()
            self._restart_monitor()

    def _select_region(self, node_id: str, region_id: str) -> None:
        item = self.scene.node_items.get(node_id)
        if item is None:
            return
        item.config["region"] = region_id
        self._dirty = True
        self.inspector.set_regions(self.regions)
        self.inspector.set_node(self._node_for(node_id))

    def _show_crop_preview(self, picker, region: Region) -> None:
        getter = getattr(picker, "crop_preview_pixmaps", None)
        if getter is None:
            return
        pixmaps = getter()
        if pixmaps is None:
            return
        full, crop = pixmaps
        self._region_samples[region.id] = crop
        frame_getter = getattr(picker, "crop_frame", None)
        if frame_getter is not None:
            crop_frame = frame_getter()
            if crop_frame is not None:
                self._region_frames[region.id] = crop_frame
        CropPreview(
            self,
            f"Region {region.id} · {region.w}x{region.h} @ {region.x},{region.y}",
            full,
            crop,
            "This is the exact area saved for this region.",
        ).exec()

    def _pick_new_region(self, node_id: str) -> None:
        picker = self._picker()
        if picker is None:
            return
        picked = self._pick_hidden(lambda: picker.pick_region(self))
        if picked is None:
            return
        region_id = self._next_region_id()
        region = Region(region_id, f"region {region_id}", picked.x, picked.y, picked.w, picked.h)
        self.regions[region.id] = region
        self.monitor_panel.set_regions(self.regions)
        self._select_region(node_id, region_id)
        self.log_panel.append(f"region {region.id}: {region.x},{region.y} {region.w}x{region.h}")
        info = getattr(picker, "last_info", lambda: {})()
        if info:
            self.log_panel.append(f"pick {info}")
        self._show_crop_preview(picker, region)
        self._restart_monitor()

    def _repick_region(self, node_id: str, region_id: str) -> None:
        existing = self.regions.get(region_id)
        if existing is None:
            return
        picker = self._picker()
        if picker is None:
            return
        picked = self._pick_hidden(lambda: picker.pick_region(self))
        if picked is None:
            return
        updated = Region(existing.id, existing.name, picked.x, picked.y, picked.w, picked.h)
        self.regions[region_id] = updated
        self.monitor_panel.set_regions(self.regions)
        self._select_region(node_id, region_id)
        self.log_panel.append(f"region {region_id}: {updated.x},{updated.y} {updated.w}x{updated.h}")
        info = getattr(picker, "last_info", lambda: {})()
        if info:
            self.log_panel.append(f"pick {info}")
        self._show_crop_preview(picker, updated)
        self._restart_monitor()

    def _pick_point(self, node_id: str) -> None:
        picker = self._picker()
        if picker is None:
            return
        point = self._pick_hidden(lambda: picker.pick_point(self))
        if point is None:
            return
        item = self.scene.node_items.get(node_id)
        if item is None:
            return
        item.config["x"], item.config["y"] = point
        item.update()
        self._dirty = True
        self.inspector.set_node(self._node_for(node_id))
        self.log_panel.append(f"point {point[0]},{point[1]}")

    def _on_region_changed(self, region: Region) -> None:
        self._dirty = True
        self.log_panel.append(f"region {region.id}: {region.x},{region.y} {region.w}x{region.h}")
        self._restart_monitor()

    def _stop_monitor(self) -> None:
        worker = self._monitor_worker
        self._monitor_worker = None
        if worker is not None:
            worker.stop()
            worker.wait(3000)

    def _restart_monitor(self) -> None:
        self._stop_monitor()
        if (
            not self.config.monitor_ocr
            or self._platform is None
            or not self.regions
            or self.controller.is_running()
            or not self.isVisible()
            or QGuiApplication.platformName() == "offscreen"
        ):
            return
        capture, _ = self._platform
        opts = OcrOptions(preset=self.config.ocr_preset, psm=self.config.psm)
        worker = MonitorWorker(capture, self.regions, opts)
        worker.captured.connect(self._on_monitor_captured)
        worker.failed.connect(self._on_monitor_failed)
        self._monitor_worker = worker
        worker.start()

    def _set_monitor_enabled(self, enabled: bool) -> None:
        self.config.monitor_ocr = enabled
        try:
            save_config(self.config, DEFAULT_CONFIG_PATH)
        except OSError:
            pass
        if enabled:
            self._restart_monitor()
        else:
            self._stop_monitor()

    def _on_monitor_captured(self, region_id: str, frame, text: str) -> None:
        region = self.regions.get(region_id)
        if region is None:
            return
        self._ocr_errors.pop(region_id, None)
        self.monitor_panel.update_preview(region_id, frame)
        self.monitor_panel.update_text(region_id, text)
        if self._debug_enabled:
            self._save_debug_crop(region_id, frame, log=False)
            self.log_panel.append(
                f"[debug] capture {region_id} {region.w}x{region.h} @ {region.x},{region.y} -> {text!r}"
            )
        self.monitor_panel.tick()

    def _on_monitor_failed(self, region_id: str, message: str) -> None:
        if self._ocr_errors.get(region_id) != message:
            self._ocr_errors[region_id] = message
            self.log_panel.append(f"ocr error {region_id}: {message}")

    def _poll_regions(self) -> None:
        """Synchronous one-shot capture used by tests and manual refresh."""
        if self._platform is None or self.controller.is_running():
            return
        capture, _ = self._platform
        opts = OcrOptions(preset=self.config.ocr_preset, psm=self.config.psm)
        for region_id, region in self.regions.items():
            try:
                frame = capture.grab(region)
                text = read(frame, opts)
            except Exception as exc:
                self._on_monitor_failed(region_id, f"{type(exc).__name__}: {exc}")
                continue
            self._on_monitor_captured(region_id, frame, text)
        self.monitor_panel.tick()

    # ---- running ----

    def _append_log(self, message: str) -> None:
        self.log_panel.append(message)

    def _set_debug(self, enabled: bool) -> None:
        self._debug_enabled = enabled
        self.config.debug = enabled
        try:
            save_config(self.config, DEFAULT_CONFIG_PATH)
        except OSError:
            pass
        self.log_panel.append(f"debug {'on' if enabled else 'off'}")

    def _debug_line(self, message: str) -> None:
        if self._debug_enabled:
            self.controller.log.emit(f"[debug] {message}")

    def _debug_capture(self, region_id: str, frame) -> None:
        if self._debug_enabled:
            self._save_debug_crop(region_id, frame, log=False)

    def _save_debug_crop(self, region_id: str, frame, *, log: bool = True) -> None:
        try:
            path = Path("/tmp/flow-debug") / f"{region_id}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            from PIL import Image

            Image.fromarray(frame[:, :, ::-1]).save(path)
            if log:
                self.log_panel.append(f"crop saved: {path}")
        except Exception as exc:
            if log:
                self.log_panel.append(f"crop save failed: {exc}")

    def _test_region(self, node_id: str) -> None:
        item = self.scene.node_items.get(node_id)
        if item is None:
            return
        region_id = item.config.get("region")
        region = self.regions.get(region_id)
        if region is None:
            self.log_panel.append(f"test ocr: no region selected on {node_id}")
            return
        try:
            capture, _ = self._ensure_platform()
        except Exception as exc:
            self.log_panel.append(f"platform unavailable: {exc}")
            return
        raw_psm = item.config.get("psm")
        try:
            psm = int(raw_psm) if raw_psm not in (None, "") else None
        except (TypeError, ValueError):
            psm = None
        opts = OcrOptions(preset=item.config.get("preset", self.config.ocr_preset), psm=psm)

        def capture_and_read():
            frame = capture.grab(region)
            text, confidence = read_with_confidence(frame, opts)
            return frame, text, confidence

        try:
            frame, text, confidence = self._pick_hidden(capture_and_read)
        except Exception as exc:
            self.log_panel.append(f"test ocr {region_id} failed: {exc}")
            return
        reference_frame = self._region_frames.get(region_id)
        ref_text, ref_confidence = "", 0
        if reference_frame is not None:
            try:
                ref_text, ref_confidence = read_with_confidence(reference_frame, opts)
            except Exception:
                pass
            self.log_panel.append(f"test ocr {region_id} selected conf={ref_confidence} -> {ref_text!r}")

        gray = to_gray(frame)
        contrast = float(gray.std()) if gray.size else 0.0
        mean = float(gray.mean()) if gray.size else 0.0
        self.monitor_panel.update_preview(region_id, frame)
        self.monitor_panel.update_text(region_id, text)
        live_size = f"{frame.shape[1]}x{frame.shape[0]}"
        ref_size = (
            f"{reference_frame.shape[1]}x{reference_frame.shape[0]}"
            if reference_frame is not None
            else "—"
        )
        self.log_panel.append(
            f"test ocr {region_id} @ {region.x},{region.y} {region.w}x{region.h} "
            f"selected={ref_size} captured={live_size} "
            f"preset={opts.preset} psm={opts.psm} conf={confidence} "
            f"contrast={contrast:.1f} -> {text!r}"
        )
        self._save_debug_crop(region_id, frame)
        stats = (
            f"selected {ref_size} · captured {live_size} · mean {mean:.0f} · "
            f"contrast {contrast:.1f} · OCR confidence {confidence}"
        )
        if not text:
            stats += " · no text detected: pick a tighter region or try the raw / single-line preset"
        dialog = OcrPreview(
            self,
            f"Region {region_id} · {region.x},{region.y} {region.w}x{region.h} "
            f"· preset {opts.preset} · psm {opts.psm}",
            frame,
            text or "(no text detected)",
            confidence,
            stats,
            reference=self._region_samples.get(region_id),
            reference_text=ref_text,
            reference_confidence=ref_confidence,
        )
        dialog.exec()

    def _toggle_run(self) -> None:
        if self.controller.is_running() or self._countdown_timer is not None:
            self._stop_run()
        else:
            # Keybind starts are always immediate. The game must already be the
            # focused window, because Wayland gives us no way to raise it.
            self._start_run(immediate=True)

    def _start_run(self, immediate: bool = False) -> None:
        if self.controller.is_running() or self._countdown_timer is not None:
            return
        self.stop_flag.clear()
        self._trace(f"start requested immediate={immediate} app_active={self.isActiveWindow()}")
        self.run_bar.set_running(True)
        self._countdown_left = 0 if immediate else self.countdown_seconds
        if self._countdown_left <= 0:
            self._do_start()
            return
        self.status.setText("arming")
        self.run_bar.countdown.setText(f"click the game · starting in {self._countdown_left}…")
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._tick_countdown)
        self._countdown_timer.start()

    def _tick_countdown(self) -> None:
        if self.stop_flag.is_set():
            self._cancel_countdown()
            self.run_bar.set_running(False)
            self.status.setText("stopped")
            return
        self._countdown_left -= 1
        if self._countdown_left <= 0:
            self._cancel_countdown()
            self._do_start()
            return
        self.run_bar.countdown.setText(f"click the game · starting in {self._countdown_left}…")

    def _cancel_countdown(self) -> None:
        if self._countdown_timer is not None:
            self._countdown_timer.stop()
            self._countdown_timer.deleteLater()
            self._countdown_timer = None
        self.run_bar.countdown.setText("")

    def _do_start(self) -> None:
        self._stop_monitor()
        if self.stop_flag.is_set():
            self.run_bar.set_running(False)
            self.status.setText("stopped")
            return
        started = False
        try:
            capture, input_backend = self._ensure_platform()
            if self.stop_flag.is_set():
                self.run_bar.set_running(False)
                self.status.setText("stopped")
                return
            monitor = self._monitor or capture.monitor()
            self._monitor = monitor
            self._trace(f"do_start stop_set={self.stop_flag.is_set()}")
            flow = self.scene.to_flow(self.flow_name.text() or "flow", monitor, self.regions)
            self.scene.clear_errors()
            self.scene.set_active_node(None)
            env = BlockEnv(
                capture,
                input_backend,
                self.regions,
                stop_flag=self.stop_flag,
                log=self._debug_line,
                capture_hook=self._debug_capture,
            )
            mode = "dry run" if self.run_bar.dry_run.isChecked() else "live"
            self.log_panel.append(f"run started ({mode}) · {len(self.regions)} region(s) · {monitor.width}x{monitor.height}")
            self.status.setText("running")
            self.controller.start(flow, self.registry, env, dry_run=self.run_bar.dry_run.isChecked())
            started = True
        except Exception as exc:
            self.log_panel.append(f"could not start run: {exc}")
            self.status.setText("start failed")
        finally:
            if not started:
                self._cancel_countdown()
                self.scene.set_active_node(None)
                self.run_bar.set_running(False)
                self._restart_monitor()

    def _stop_run(self) -> None:
        self._trace(f"stop requested app_active={self.isActiveWindow()}")
        self._cancel_countdown()
        self.stop_flag.set()
        self.controller.stop()
        self.scene.set_active_node(None)
        self.status.setText("stopping…" if self.controller.is_running() else "stopped")
        if not self.controller.is_running():
            self.run_bar.set_running(False)

    def _on_active(self, node_id: str) -> None:
        self.scene.set_active_node(node_id or None)
        if node_id:
            item = self.scene.node_items.get(node_id)
            label = item.label if item is not None else node_id
            self.status.setText(f"running · {node_id} {label}")

    def _on_step(self, node_id: str, port: str, text: str) -> None:
        item = self.scene.node_items.get(node_id)
        label = item.label if item is not None else node_id
        shown = "stop" if port in ("", "None") else port
        suffix = f"  {text[:80]!r}" if text else ""
        self._trace(f"step {node_id} {label} -> {shown}")
        self.log_panel.append(f"{node_id} {label} -> {shown}{suffix}")
        self.status.setText(f"running · {node_id} {label} → {shown}")

    def _on_run_error(self, node_id: str, message: str) -> None:
        self.scene.set_node_error(node_id, True)
        self.log_panel.append(f"error {node_id}: {message}")

    def _trace(self, message: str) -> None:
        try:
            path = Path("/tmp/flow-debug/run.log")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as handle:
                handle.write(f"{time.strftime('%H:%M:%S')} {message}\n")
        except OSError:
            pass

    def _on_finished(self, result) -> None:
        self._trace(f"finished {result.status} steps={result.steps} error={result.error}")
        self._cancel_countdown()
        self.stop_flag.clear()
        self.scene.set_active_node(None)
        self.run_bar.set_running(False)
        message = f"run {result.status} after {result.steps} steps"
        if result.error:
            message += f": {result.error}"
            if result.node_id:
                self.scene.set_node_error(result.node_id, True)
        self.log_panel.append(message)
        self.status.setText(result.status)
        self._restart_monitor()

    def show_status(self, text: str) -> None:
        self.status.setText(text)

    def closeEvent(self, event) -> None:
        self.stop_flag.set()
        self.controller.stop()
        if self._hotkeys is not None:
            self._hotkeys.shutdown()
        self.controller.wait(3000)
        self._stop_monitor()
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
