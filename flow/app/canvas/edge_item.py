from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsPathItem

from flow.app import theme


class EdgeItem(QGraphicsPathItem):
    def __init__(self, src, port: str, dst) -> None:
        super().__init__()
        self.src = src
        self.port = port
        self.dst = dst
        self.setPen(QPen(QColor(theme.ACCENT), 1.4))
        self.setZValue(-1)
        self.update_path()

    def update_path(self) -> None:
        from PySide6.QtGui import QPainterPath

        start = self.src.port_anchor(self.port)
        end = self.dst.top_anchor()
        dx = max(abs(end.x() - start.x()) * 0.5, 30)
        path = QPainterPath(start)
        path.cubicTo(start.x() + dx, start.y(), end.x() - dx, end.y(), end.x(), end.y())
        self.setPath(path)
