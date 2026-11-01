from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from flow.app import theme
from flow.engine.registry import BlockRegistry
from flow.persistence.config import AppConfig


class MainWindow(QMainWindow):
    def __init__(self, registry: BlockRegistry, config: AppConfig) -> None:
        super().__init__()
        self.registry = registry
        self.config = config
        self.setWindowTitle("flow")
        self.resize(1280, 800)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top = QFrame()
        top.setObjectName("TopBar")
        top_row = QHBoxLayout(top)
        top_row.setContentsMargins(10, 6, 10, 6)
        title = QLabel("flow")
        title.setObjectName("Title")
        self.run_button = QPushButton("Run")
        self.run_button.setObjectName("Run")
        self.dry_run_checkbox = QWidget()
        self.status = QLabel("ready")
        self.status.setObjectName("Status")
        top_row.addWidget(title)
        top_row.addStretch(1)
        top_row.addWidget(self.status)
        top_row.addWidget(self.run_button)
        root.addWidget(top)

        split = QSplitter(Qt.Horizontal)
        self.palette = QWidget()
        self.canvas = QWidget()
        right = QWidget()
        right_col = QVBoxLayout(right)
        right_col.setContentsMargins(0, 0, 0, 0)
        self.inspector = QWidget()
        self.monitor_panel = QWidget()
        right_col.addWidget(self.inspector, 2)
        right_col.addWidget(self.monitor_panel, 1)
        self.palette.setMinimumWidth(168)
        right.setMinimumWidth(280)
        split.addWidget(self.palette)
        split.addWidget(self.canvas)
        split.addWidget(right)
        split.setSizes([168, 760, 300])

        self.log_panel = QWidget()
        self.run_bar = QWidget()
        root.addWidget(split, 1)
        root.addWidget(self.log_panel)

        self.setCentralWidget(central)
        self.setStyleSheet(theme.STYLESHEET)

    def show_status(self, text: str) -> None:
        self.status.setText(text)
