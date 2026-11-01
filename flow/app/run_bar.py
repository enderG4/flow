from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QWidget

from flow.app import theme


class RunBar(QWidget):
    started = Signal()
    stop_requested = Signal()
    dry_run_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        self.start_button = QPushButton("Start")
        self.start_button.setObjectName("Run")
        self.stop_button = QPushButton("Stop")
        self.dry_run = QCheckBox("Dry run")
        self.countdown = QLabel("")
        self.countdown.setStyleSheet(f"color: {theme.ACCENT2}; font-family: {theme.MONO_FONT};")
        self.start_button.clicked.connect(self.started)
        self.stop_button.clicked.connect(self.stop_requested)
        self.dry_run.toggled.connect(self.dry_run_changed)
        layout.addWidget(self.start_button)
        layout.addWidget(self.stop_button)
        layout.addWidget(self.dry_run)
        layout.addStretch(1)
        layout.addWidget(self.countdown)

    def set_running(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
