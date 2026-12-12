from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QRubberBand, QWidget

from flow.app import theme

import numpy as np

from flow.app.region_math import overlay_to_region
from flow.platform.base import CaptureBackend
from flow.regions.model import Region


def overlay_rect(x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int, int]:
    return (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))


class _Overlay(QWidget):
    def __init__(self, pixmap: QPixmap, geometry: QRect, pick_point: bool) -> None:
        super().__init__()
        self.pick_point = pick_point
        self.result: tuple[int, int, int, int] | None = None
        self._origin = QPoint()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setCursor(Qt.CrossCursor)
        self._pixmap = pixmap
        self.setGeometry(geometry)
        self._rubber = QRubberBand(QRubberBand.Rectangle, self)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self._pixmap)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._origin = event.position().toPoint()
            self._rubber.setGeometry(QRect(self._origin, self._origin))
            self._rubber.show()

    def mouseMoveEvent(self, event) -> None:
        if self._rubber.isVisible():
            self._rubber.setGeometry(QRect(self._origin, event.position().toPoint()).normalized())

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        p = event.position().toPoint()
        if self.pick_point:
            self.result = (p.x(), p.y(), 0, 0)
        else:
            x, y, w, h = overlay_rect(self._origin.x(), self._origin.y(), p.x(), p.y())
            if w > 2 and h > 2:
                self.result = (x, y, w, h)
        self.close()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.result = None
            self.close()


class RegionPicker(QWidget):
    def __init__(self, capture: CaptureBackend) -> None:
        super().__init__()
        self.capture = capture

    def _snapshot(self) -> QPixmap:
        monitor = self.capture.monitor()
        frame = self.capture.grab(Region("full", "full", 0, 0, monitor.width, monitor.height))
        self._last_frame = frame
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        h, w, _ = rgb.shape
        image = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(image)

    def _crop_rect(self, result, overlay_w: int, overlay_h: int) -> QRect | None:
        pixmap = getattr(self, "_last_pixmap", None)
        if pixmap is None or result is None:
            return None
        x, y, w, h = result
        sx = pixmap.width() / overlay_w if overlay_w else 1.0
        sy = pixmap.height() / overlay_h if overlay_h else 1.0
        return QRect(int(x * sx), int(y * sy), max(1, int(w * sx)), max(1, int(h * sy)))

    def _save_pick_crop(self, result, overlay_w: int, overlay_h: int) -> None:
        pixmap = getattr(self, "_last_pixmap", None)
        rect = self._crop_rect(result, overlay_w, overlay_h)
        if pixmap is None or rect is None:
            return
        from pathlib import Path

        try:
            Path("/tmp/flow-debug").mkdir(parents=True, exist_ok=True)
            pixmap.copy(rect).save("/tmp/flow-debug/pick-region.png")
        except Exception:
            pass

    def crop_frame(self) -> np.ndarray | None:
        frame = getattr(self, "_last_frame", None)
        overlay = getattr(self, "_last_overlay", None)
        rect = self._crop_rect(getattr(self, "_last_result", None), *overlay) if overlay else None
        if frame is None or rect is None:
            return None
        return frame[rect.y() : rect.y() + rect.height(), rect.x() : rect.x() + rect.width()].copy()

    def crop_preview_pixmaps(self) -> tuple[QPixmap, QPixmap] | None:
        pixmap = getattr(self, "_last_pixmap", None)
        overlay = getattr(self, "_last_overlay", None)
        rect = self._crop_rect(getattr(self, "_last_result", None), *overlay) if overlay else None
        if pixmap is None or rect is None:
            return None
        full = pixmap.copy()
        painter = QPainter(full)
        painter.setPen(QPen(QColor(theme.ACCENT2), 3))
        painter.drawRect(rect)
        painter.end()
        return full, pixmap.copy(rect)

    def _run(self, pick_point: bool):
        monitor = self.capture.monitor()
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geometry = screen.geometry()
        else:
            geometry = QRect(monitor.x, monitor.y, monitor.width, monitor.height)
        pixmap = self._snapshot()
        self._last_pixmap = pixmap
        try:
            from pathlib import Path

            Path("/tmp/flow-debug").mkdir(parents=True, exist_ok=True)
            pixmap.save("/tmp/flow-debug/pick-full.png")
        except Exception:
            pass
        overlay = _Overlay(pixmap, geometry, pick_point)
        overlay.show()
        overlay.raise_()
        overlay_geometry = overlay.geometry()
        self._last_info = {
            "screen": (geometry.x(), geometry.y(), geometry.width(), geometry.height()),
            "overlay": (
                overlay_geometry.x(),
                overlay_geometry.y(),
                overlay_geometry.width(),
                overlay_geometry.height(),
            ),
            "pixmap": (pixmap.width(), pixmap.height()),
            "monitor": (monitor.x, monitor.y, monitor.width, monitor.height),
        }
        while overlay.isVisible():
            QApplication.processEvents()
        return overlay.result, overlay.width(), overlay.height(), monitor

    def pick_region(self, parent=None) -> Region | None:
        result, ow, oh, monitor = self._run(False)
        if result is None:
            return None
        self._last_result = result
        self._last_overlay = (ow, oh)
        self._save_pick_crop(result, ow, oh)
        x, y, width, height = result
        region = overlay_to_region(monitor, x, y, x + width, y + height, ow, oh)
        info = dict(getattr(self, "_last_info", {}))
        info["selection"] = result
        info["overlay_used"] = (ow, oh)
        info["region"] = (region.x, region.y, region.w, region.h)
        self._last_info = info
        try:
            from pathlib import Path

            path = Path("/tmp/flow-debug/pick-info.txt")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(f"{key}: {value}" for key, value in info.items()) + "\n")
        except Exception:
            pass
        return region

    def last_info(self) -> dict:
        return dict(getattr(self, "_last_info", {}))

    def pick_point(self, parent=None) -> tuple[int, int] | None:
        result, ow, oh, monitor = self._run(True)
        if result is None:
            return None
        x = int(round(result[0] * monitor.width / ow)) if ow else result[0]
        y = int(round(result[1] * monitor.height / oh)) if oh else result[1]
        return x, y
