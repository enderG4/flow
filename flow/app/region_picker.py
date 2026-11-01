from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import QRubberBand, QWidget

from flow.platform.base import CaptureBackend
from flow.regions.model import Region


def overlay_rect(x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int, int]:
    return (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))


class _Overlay(QWidget):
    def __init__(self, pixmap: QPixmap, pick_point: bool) -> None:
        super().__init__()
        self.pick_point = pick_point
        self.result: tuple[int, int, int, int] | None = None
        self._origin = QPoint()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setCursor(Qt.CrossCursor)
        self._label = None
        self._pixmap = pixmap
        screen = QGuiApplication.primaryScreen()
        self._geometry = screen.geometry() if screen else QRect(0, 0, pixmap.width(), pixmap.height())
        self.setGeometry(self._geometry)
        self._rubber = QRubberBand(QRubberBand.Rectangle, self)

    def paintEvent(self, event) -> None:
        from PySide6.QtGui import QPainter

        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._pixmap)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._origin = event.position().toPoint()
            self._rubber.setGeometry(QRect(self._origin, self._origin))
            self._rubber.show()

    def mouseMoveEvent(self, event) -> None:
        if self._rubber.isVisible():
            self._rubber.setGeometry(
                QRect(self._origin, event.position().toPoint()).normalized()
            )

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        p = event.position().toPoint()
        x, y, w, h = overlay_rect(self._origin.x(), self._origin.y(), p.x(), p.y())
        if self.pick_point:
            self.result = (p.x(), p.y(), 0, 0)
        elif w > 2 and h > 2:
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
        from PySide6.QtGui import QImage

        import numpy as np

        monitor = self.capture.monitor()
        frame = self.capture.grab(
            Region("full", "full", monitor.x, monitor.y, monitor.width, monitor.height)
        )
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        h, w, _ = rgb.shape
        image = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(image)

    def _run(self, pick_point: bool):
        overlay = _Overlay(self._snapshot(), pick_point)
        overlay.showFullScreen()
        while overlay.isVisible():
            from PySide6.QtWidgets import QApplication

            QApplication.processEvents()
        return overlay.result

    def pick_region(self, parent=None) -> Region | None:
        result = self._run(False)
        if result is None:
            return None
        x, y, w, h = result
        return Region(f"r{abs(hash((x, y, w, h))) % 100000}", f"region {x},{y}", x, y, w, h)

    def pick_point(self, parent=None) -> tuple[int, int] | None:
        result = self._run(True)
        return None if result is None else (result[0], result[1])
