from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import QGraphicsItem

from flow.app import theme

HEADER_H = 22
WIDTH = 150


class NodeItem(QGraphicsItem):
    def __init__(self, node_id: str, type: str, ports: list[str]) -> None:
        super().__init__()
        self.node_id = node_id
        self.type = type
        self.ports = ports
        self.config: dict = {}
        self.error = False
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.height = HEADER_H + 18 + 10 * max(len(ports), 1)
        self.edges: list = []

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, WIDTH, self.height)

    def paint(self, painter, option, widget=None) -> None:
        rect = self.boundingRect()
        selected = self.isSelected()
        border = "#ff5c5c" if self.error else (theme.ACCENT if selected else theme.BORDER_STRONG)
        painter.setBrush(QBrush(QColor(theme.PANEL)))
        painter.setPen(QPen(QColor(border), 1))
        painter.drawRoundedRect(rect, 3, 3)

        painter.setBrush(QBrush(QColor(theme.PANEL_ALT)))
        painter.setPen(Qt.NoPen)
        painter.drawRect(QRectF(0, 0, WIDTH, HEADER_H))

        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        painter.setPen(QPen(QColor(theme.ACCENT)))
        painter.drawText(QRectF(8, 0, WIDTH - 16, HEADER_H), Qt.AlignVCenter, self.type)

        painter.setPen(QPen(QColor(theme.MUTED)))
        for i, port in enumerate(self.ports):
            y = HEADER_H + 4 + i * 10
            painter.drawText(QRectF(10, y, WIDTH - 24, 10), Qt.AlignVCenter, port)
            painter.setBrush(QBrush(QColor(theme.ACCENT2 if port == "error" else theme.ACCENT)))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(WIDTH - 10, y + 2, 6, 6))

    def port_anchor(self, port: str):
        try:
            i = self.ports.index(port)
        except ValueError:
            i = 0
        return self.mapToScene(WIDTH - 4, HEADER_H + 7 + i * 10)

    def top_anchor(self):
        return self.mapToScene(WIDTH / 2, 0)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for edge in self.edges:
                edge.update_path()
        return super().itemChange(change, value)
