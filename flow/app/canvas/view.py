from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsView

from flow.app import theme
from flow.app.canvas.node_item import NodeItem
from flow.app.canvas.scene import CanvasScene, find_port_at


class CanvasView(QGraphicsView):
    """Canvas view with drag-to-wire on node ports."""

    def __init__(self, scene: CanvasScene) -> None:
        super().__init__(scene)
        self.canvas_scene = scene
        self._wire_from = None
        self._temp: QGraphicsPathItem | None = None
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            hit = find_port_at(self.canvas_scene, pos)
            if hit is not None:
                self._wire_from = hit
                self._temp = QGraphicsPathItem()
                self._temp.setPen(QPen(theme.ACCENT2, 1.2, Qt.DashLine))
                self.canvas_scene.addItem(self._temp)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._wire_from is not None and self._temp is not None:
            src, port = self._wire_from
            start = src.port_anchor(port)
            end = self.mapToScene(event.position().toPoint())
            path = QPainterPath(start)
            path.lineTo(end)
            self._temp.setPath(path)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._wire_from is not None and self._temp is not None:
            src, port = self._wire_from
            item = self.canvas_scene.itemAt(self.mapToScene(event.position().toPoint()), self.transform())
            while item is not None and not isinstance(item, NodeItem):
                item = item.parentItem()
            if isinstance(item, NodeItem) and item is not src:
                self.canvas_scene.connect_nodes(src, port, item)
            self.canvas_scene.removeItem(self._temp)
            self._wire_from = None
            self._temp = None
            return
        super().mouseReleaseEvent(event)
