import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainterPath, QPainterPathStroker, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem

from flow.app import theme

MARGIN = 26


class EdgeItem(QGraphicsPathItem):
    def __init__(self, src, port: str, dst) -> None:
        super().__init__()
        self.src = src
        self.port = port
        self.dst = dst
        self.label = port
        self._label_frac = 0.22
        self._lane = len([edge for edge in dst.edges if edge.dst is dst])
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setZValue(-1)
        self.update_path()

    def color(self) -> QColor:
        return QColor(theme.ACCENT2 if self.port == "error" else theme.ACCENT)

    def update_path(self) -> None:
        start = self.src.port_anchor(self.port)
        end = self.dst.input_anchor()
        path = QPainterPath(start)
        lane = self._lane * 8
        if end.x() >= start.x() + 2 * MARGIN:
            mid_x = (start.x() + end.x()) / 2 + lane
            path.lineTo(mid_x, start.y())
            path.lineTo(mid_x, end.y())
            path.lineTo(end.x(), end.y())
            self._label_frac = 0.22
        else:
            right_x = start.x() + MARGIN + lane
            left_x = end.x() - MARGIN
            lane_y = min(start.y(), end.y()) - 40 - self._lane * 16
            path.lineTo(right_x, start.y())
            path.lineTo(right_x, lane_y)
            path.lineTo(left_x, lane_y)
            path.lineTo(left_x, end.y())
            path.lineTo(end.x(), end.y())
            self._label_frac = 0.5
        self.setPath(path)
        self.update()

    def boundingRect(self) -> QRectF:
        return super().boundingRect().adjusted(-50, -40, 50, 40)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(14)
        return stroker.createStroke(self.path())

    def paint(self, painter, option, widget=None) -> None:
        path = self.path()
        if path.isEmpty():
            return
        color = self.color()
        width = 2.6 if self.isSelected() else 1.6
        painter.setPen(QPen(color, width))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

        end = path.pointAtPercent(1.0)
        before = path.pointAtPercent(0.98)
        angle = math.atan2(end.y() - before.y(), end.x() - before.x())
        size = 8.0
        arrow = QPolygonF(
            [
                end,
                QPointF(end.x() - size * math.cos(angle - 0.45), end.y() - size * math.sin(angle - 0.45)),
                QPointF(end.x() - size * math.cos(angle + 0.45), end.y() - size * math.sin(angle + 0.45)),
            ]
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPolygon(arrow)

        mid = path.pointAtPercent(self._label_frac)
        font = QFont("monospace")
        font.setPointSize(8)
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(self.label)
        rect = QRectF(mid.x() - text_width / 2 - 6, mid.y() - 9, text_width + 12, 18)
        painter.setBrush(QBrush(QColor(theme.PANEL_ALT)))
        painter.setPen(QPen(color, 1.0))
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(QPen(color))
        painter.drawText(rect, Qt.AlignCenter, self.label)
