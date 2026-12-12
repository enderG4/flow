from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPen
from PySide6.QtWidgets import QGraphicsItem

from flow.app import theme
from flow.app.icons import block_pixmap

WIDTH = 200
HEADER_H = 26
SUMMARY_H = 18
PORT_H = 18
BOTTOM_PAD = 8
SOCKET_INSET = 6
SOCKET_R = 4.5
ICON_SIZE = 13

TYPE_LABELS = {
    "start": "Start",
    "read_text": "Read Text",
    "wait": "Wait",
    "sleep": "Sleep",
    "decide": "Decide",
    "decide_image": "Decide Image",
    "click": "Click",
    "key": "Key",
    "exit": "Exit",
}


class NodeItem(QGraphicsItem):
    def __init__(self, node_id: str, type: str, ports: list[str]) -> None:
        super().__init__()
        self.node_id = node_id
        self.type = type
        self.label = TYPE_LABELS.get(type, type)
        self.ports = ports
        self.config: dict = {}
        self.error = False
        self.active = False
        self.highlight = False
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.rows = max(len(ports), 1)
        self.height = HEADER_H + SUMMARY_H + PORT_H * self.rows + BOTTOM_PAD
        self.icon_pixmap = block_pixmap(type, ICON_SIZE, theme.ACCENT)
        self.edges: list = []
        self.setToolTip(f"{self.label} ({self.type})")

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, WIDTH, self.height)

    def width(self) -> float:
        return WIDTH

    def port_y(self, index: int) -> float:
        return HEADER_H + SUMMARY_H + PORT_H * index + PORT_H / 2

    def input_anchor(self):
        center = HEADER_H + SUMMARY_H + (PORT_H * self.rows) / 2
        return self.mapToScene(SOCKET_INSET, center)

    def top_anchor(self):
        return self.input_anchor()

    def port_anchor(self, port: str):
        index = self.ports.index(port) if port in self.ports else 0
        return self.mapToScene(WIDTH - SOCKET_INSET, self.port_y(index))

    def _outgoing(self, port: str) -> bool:
        return any(edge.src is self and edge.port == port for edge in self.edges)

    def _incoming(self) -> bool:
        return any(edge.dst is self for edge in self.edges)

    def summary(self) -> str:
        cfg = self.config
        if self.type == "read_text":
            return f"{cfg.get('region') or 'no region'} · {cfg.get('preset', 'auto')}"
        if self.type == "wait":
            pattern = cfg.get("pattern") or "no pattern"
            return f"{cfg.get('region') or 'no region'} · {cfg.get('mode', 'contains')} {pattern}"
        if self.type == "sleep":
            return f"{cfg.get('duration_ms', 0)} ms"
        if self.type == "click":
            return f"{cfg.get('x', 0)},{cfg.get('y', 0)} · {cfg.get('button', 'left')}"
        if self.type == "decide":
            return "runs your decide(ctx)"
        if self.type == "decide_image":
            return f"{cfg.get('region') or 'no region'} · {cfg.get('scale', 50)}%"
        if self.type == "key":
            return f"{cfg.get('key', '?')} x{cfg.get('times', 1)} · {cfg.get('hold_ms', 0)}ms"
        if self.type == "start":
            return "flow entry"
        if self.type == "exit":
            return "stop run"
        return ""

    def _socket(self, painter, x: float, y: float, color: QColor, filled: bool) -> None:
        painter.setPen(QPen(color, 1.4))
        painter.setBrush(QBrush(color) if filled else QBrush(QColor(theme.PANEL)))
        painter.drawEllipse(QRectF(x - SOCKET_R, y - SOCKET_R, SOCKET_R * 2, SOCKET_R * 2))

    def paint(self, painter, option, widget=None) -> None:
        rect = QRectF(0, 0, WIDTH, self.height)
        if self.error:
            border, width = "#ff5c5c", 2.4 if self.active else 1.6
        elif self.active:
            border, width = theme.ACCENT2, 3.0
        elif self.highlight:
            border, width = theme.ACCENT2, 2.0
        elif self.isSelected():
            border, width = theme.ACCENT, 1.4
        else:
            border, width = theme.BORDER_STRONG, 1.0
        painter.setBrush(QBrush(QColor(theme.PANEL)))
        painter.setPen(QPen(QColor(border), width))
        painter.drawRoundedRect(rect, 4, 4)

        painter.setBrush(QBrush(QColor(theme.PANEL_ALT)))
        painter.setPen(Qt.NoPen)
        painter.drawRect(QRectF(1, 1, WIDTH - 2, HEADER_H))
        painter.drawPixmap(
            QRectF(8, (HEADER_H - ICON_SIZE) / 2, ICON_SIZE, ICON_SIZE).toRect(),
            self.icon_pixmap,
        )
        if self.active:
            painter.setBrush(QBrush(QColor(theme.ACCENT2)))
            painter.drawEllipse(QRectF(WIDTH - 62, HEADER_H / 2 - 3, 6, 6))

        header_font = QFont("monospace")
        header_font.setPointSize(9)
        header_font.setBold(True)
        painter.setFont(header_font)
        painter.setPen(QPen(QColor(theme.ACCENT)))
        painter.drawText(QRectF(25, 0, WIDTH - 95, HEADER_H), Qt.AlignVCenter, self.label)

        id_font = QFont("monospace")
        id_font.setPointSize(8)
        painter.setFont(id_font)
        painter.setPen(QPen(QColor(theme.DIM)))
        painter.drawText(QRectF(WIDTH - 54, 0, 44, HEADER_H), Qt.AlignVCenter | Qt.AlignRight, self.node_id)

        summary_font = QFont("monospace")
        summary_font.setPointSize(8)
        painter.setFont(summary_font)
        painter.setPen(QPen(QColor(theme.MUTED)))
        metrics = QFontMetrics(summary_font)
        summary = metrics.elidedText(self.summary(), Qt.ElideRight, WIDTH - 30)
        painter.drawText(QRectF(10, HEADER_H, WIDTH - 20, SUMMARY_H), Qt.AlignVCenter, summary)

        input_y = HEADER_H + SUMMARY_H + (PORT_H * self.rows) / 2
        self._socket(painter, SOCKET_INSET, input_y, QColor(theme.MUTED), self._incoming())
        painter.setPen(QPen(QColor(theme.DIM)))
        painter.setFont(summary_font)
        painter.drawText(QRectF(SOCKET_INSET + 8, input_y - 7, 20, 14), Qt.AlignVCenter, "in")

        port_font = QFont("monospace")
        port_font.setPointSize(8)
        painter.setFont(port_font)
        metrics = QFontMetrics(port_font)
        for index, port in enumerate(self.ports):
            y = self.port_y(index)
            color = QColor(theme.ACCENT2 if port == "error" else theme.ACCENT)
            label = metrics.elidedText(port, Qt.ElideRight, WIDTH - 34)
            painter.setPen(QPen(color))
            painter.drawText(QRectF(10, y - PORT_H / 2, WIDTH - 28, PORT_H), Qt.AlignVCenter | Qt.AlignRight, label)
            self._socket(painter, WIDTH - SOCKET_INSET, y, color, self._outgoing(port))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for edge in self.edges:
                edge.update_path()
        return super().itemChange(change, value)
