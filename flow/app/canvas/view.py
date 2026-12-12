import math

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsView, QToolTip

from flow.app import theme
from flow.app.canvas.node_item import NodeItem
from flow.app.canvas.scene import CanvasScene, find_port_at

GRID = 24
CAMERA_PADDING = 360


class CanvasView(QGraphicsView):
    """Canvas view with drag-to-wire on labelled node sockets."""

    def __init__(self, scene: CanvasScene) -> None:
        super().__init__(scene)
        self.canvas_scene = scene
        self._wire_from = None
        self._temp: QGraphicsPathItem | None = None
        self._hover_node: NodeItem | None = None
        self._panning = False
        self._pan_origin = QPoint()
        self._zoom = 1.0
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setMouseTracking(True)

    def _wire_color(self, port: str) -> QColor:
        return QColor(theme.ACCENT2 if port == "error" else theme.ACCENT)

    def _wire_path(self, start, end) -> QPainterPath:
        dx = max(abs(end.x() - start.x()) * 0.5, 40)
        path = QPainterPath(start)
        path.cubicTo(start.x() + dx, start.y(), end.x() - dx, end.y(), end.x(), end.y())
        return path

    def _node_at(self, pos):
        nodes = list(self.canvas_scene.node_items.values())
        for node in reversed(nodes):
            anchor = node.input_anchor()
            dx = anchor.x() - pos.x()
            dy = anchor.y() - pos.y()
            if dx * dx + dy * dy <= 22 * 22:
                return node
        for node in reversed(nodes):
            if node.sceneBoundingRect().contains(pos):
                return node
        return None

    def _set_highlight(self, node: NodeItem | None) -> None:
        if self._hover_node is node:
            return
        if self._hover_node is not None:
            self._hover_node.highlight = False
            self._hover_node.update()
        self._hover_node = node
        if node is not None:
            node.highlight = True
            node.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_origin = event.position().toPoint()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            hit = find_port_at(self.canvas_scene, pos)
            if hit is not None:
                self._wire_from = hit
                self._temp = QGraphicsPathItem()
                self._temp.setPen(QPen(self._wire_color(hit[1]), 1.6, Qt.DashLine))
                self._temp.setZValue(10)
                self.canvas_scene.addItem(self._temp)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._panning:
            point = event.position().toPoint()
            delta = point - self._pan_origin
            self._pan_origin = point
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            event.accept()
            return
        if self._wire_from is not None and self._temp is not None:
            src, port = self._wire_from
            end = self.mapToScene(event.position().toPoint())
            self._temp.setPath(self._wire_path(src.port_anchor(port), end))
            self._set_highlight(self._node_at(end))
            return
        pos = self.mapToScene(event.position().toPoint())
        hit = find_port_at(self.canvas_scene, pos)
        if hit is not None:
            node, port = hit
            QToolTip.showText(event.globalPosition().toPoint(), f"{node.label} → {port}", self)
        else:
            QToolTip.hideText()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton and self._panning:
            self._panning = False
            self.unsetCursor()
            return
        if self._wire_from is not None and self._temp is not None:
            src, port = self._wire_from
            node = self._node_at(self.mapToScene(event.position().toPoint()))
            if node is not None and node is not src:
                self.canvas_scene.connect_nodes(src, port, node)
            self.canvas_scene.removeItem(self._temp)
            self._wire_from = None
            self._temp = None
            self._set_highlight(None)
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        target = self._zoom * factor
        if 0.4 <= target <= 2.5:
            self._zoom = target
            self.scale(factor, factor)
        event.accept()

    def focus_beyond_last(self) -> None:
        if not self.canvas_scene.node_items:
            return
        rect = self.canvas_scene.itemsBoundingRect()
        padded = rect.adjusted(-80, -80, CAMERA_PADDING, 120)
        self.setSceneRect(padded)
        self.centerOn(rect.right() + CAMERA_PADDING / 2, rect.center().y())

    def drawBackground(self, painter, rect) -> None:
        painter.fillRect(rect, QColor(theme.BG))
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        left = int(math.floor(rect.left() / GRID) * GRID)
        top = int(math.floor(rect.top() / GRID) * GRID)
        dots = [
            QPointF(x, y)
            for x in range(left, int(rect.right()) + 1, GRID)
            for y in range(top, int(rect.bottom()) + 1, GRID)
        ]
        if dots:
            painter.drawPoints(QPolygonF(dots))
