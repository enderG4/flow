from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from flow.app import theme

BASE = 18.0


def _draw(painter: QPainter, node_type: str) -> None:
    if node_type == "start":
        painter.drawPolygon(QPolygonF([QPointF(5, 3), QPointF(15, 9), QPointF(5, 15)]))
    elif node_type == "read_text":
        painter.drawRoundedRect(QRectF(2.5, 4, 13, 10), 1.5, 1.5)
        painter.drawLine(QPointF(5.5, 7.5), QPointF(12.5, 7.5))
        painter.drawLine(QPointF(5.5, 10.5), QPointF(10, 10.5))
    elif node_type == "wait":
        painter.drawPolyline(
            QPolygonF(
                [
                    QPointF(5, 2.5),
                    QPointF(13, 2.5),
                    QPointF(9, 8.5),
                    QPointF(13, 15.5),
                    QPointF(5, 15.5),
                    QPointF(9, 8.5),
                    QPointF(5, 2.5),
                ]
            )
        )
    elif node_type == "sleep":
        painter.drawEllipse(QRectF(2.8, 2.8, 12.4, 12.4))
        painter.drawLine(QPointF(9, 9), QPointF(9, 5))
        painter.drawLine(QPointF(9, 9), QPointF(12, 10.5))
    elif node_type == "decide":
        painter.drawPolygon(
            QPolygonF([QPointF(9, 2), QPointF(16, 9), QPointF(9, 16), QPointF(2, 9)])
        )
    elif node_type == "decide_image":
        painter.drawRoundedRect(QRectF(2, 4.5, 14, 10), 1.2, 1.2)
        painter.setBrush(QColor(painter.pen().color()))
        painter.drawEllipse(QRectF(4.6, 6.6, 2.4, 2.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(
            QPolygonF(
                [
                    QPointF(3.5, 13),
                    QPointF(7, 9),
                    QPointF(9.5, 11.5),
                    QPointF(11.5, 9.5),
                    QPointF(14.5, 12.5),
                ]
            )
        )
    elif node_type == "click":
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(5, 2.5),
                    QPointF(13.5, 8),
                    QPointF(9.8, 9.2),
                    QPointF(11.8, 14),
                    QPointF(9.8, 15),
                    QPointF(8, 10.2),
                    QPointF(5, 13),
                ]
            )
        )
    elif node_type == "key":
        painter.drawRoundedRect(QRectF(2, 5, 14, 9), 1.5, 1.5)
        painter.setBrush(QColor(painter.pen().color()))
        for x in (5, 8.2, 11.4):
            for y in (7.8, 10.4):
                painter.drawEllipse(QPointF(x, y), 0.7, 0.7)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(5.5, 12.4), QPointF(12.5, 12.4))
    elif node_type == "exit":
        painter.drawRoundedRect(QRectF(4, 2.5, 10, 13), 1.2, 1.2)
        painter.drawLine(QPointF(6.5, 6), QPointF(11.5, 12))
        painter.drawLine(QPointF(11.5, 6), QPointF(6.5, 12))
    else:
        painter.drawEllipse(QRectF(3.5, 3.5, 11, 11))
        painter.setBrush(QColor(painter.pen().color()))
        painter.drawEllipse(QPointF(9, 9), 1.4, 1.4)


def block_pixmap(node_type: str, size: int = 18, color: str | None = None) -> QPixmap:
    scale = 2
    pixmap = QPixmap(int(size * scale), int(size * scale))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size * scale / BASE, size * scale / BASE)
        pen = QPen(QColor(color or theme.ACCENT))
        pen.setWidthF(1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        _draw(painter, node_type)
    finally:
        painter.end()
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def block_icon(node_type: str, size: int = 18, color: str | None = None) -> QIcon:
    return QIcon(block_pixmap(node_type, size, color))
