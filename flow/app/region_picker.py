from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QRubberBand, QWidget

import numpy as np

from flow.app.region_math import overlay_to_region
from flow.platform.base import CaptureBackend
from flow.regions.model import Region


def overlay_rect(x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int, int]:
    return (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))


class _Overlay(QWidget):
    def __init__(self, pixmap: QPixmap, monitor, pick_point: bool) -> None:
        super().__init__()
        self.pick_point = pick_point
        self.monitor = monitor
        self.result: tuple[int, int, int, int] | None = None
        self._origin = QPoint()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setCursor(Qt.CrossCursor)
        self._pixmap = pixmap
        self.setGeometry(monitor.x, monitor.y, monitor.width, monitor.height)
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
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        h, w, _ = rgb.shape
        image = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(image)

    def _run(self, pick_point: bool):
        monitor = self.capture.monitor()
        overlay = _Overlay(self._snapshot(), monitor, pick_point)
        overlay.show()
        overlay.setGeometry(monitor.x, monitor.y, monitor.width, monitor.height)
        overlay.raise_()
        while overlay.isVisible():
            QApplication.processEvents()
        return overlay.result, overlay.width(), overlay.height(), monitor

    def pick_region(self, parent=None) -> Region | None:
        result, ow, oh, monitor = self._run(False)
        if result is None:
            return None
        return overlay_to_region(monitor, *result, ow, oh)

    def pick_point(self, parent=None) -> tuple[int, int] | None:
        result, ow, oh, monitor = self._run(True)
        if result is None:
            return None
        x = int(round(result[0] * monitor.width / ow)) if ow else result[0]
        y = int(round(result[1] * monitor.height / oh)) if oh else result[1]
        return x, y
