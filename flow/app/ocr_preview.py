import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)


class OcrPreview(QDialog):
    def __init__(
        self,
        parent,
        title: str,
        frame: np.ndarray,
        text: str,
        confidence: int,
        stats: str,
        reference: QPixmap | None = None,
        reference_text: str = "",
        reference_confidence: int = 0,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("OCR preview")
        self.resize(700, 620 if reference is not None else 460)
        layout = QVBoxLayout(self)

        self.title = QLabel(title)
        self.title.setStyleSheet("font-family: monospace;")
        layout.addWidget(self.title)

        self.reference = None
        if reference is not None:
            self.reference = QLabel()
            self.reference.setAlignment(Qt.AlignCenter)
            scaled = reference.scaled(640, 240, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.reference.setPixmap(scaled)
            self.reference.setFixedSize(scaled.size())
            self.reference_title = QLabel(
                f"Selected crop (when picked) — {reference.width()}×{reference.height()}:"
            )
            layout.addWidget(self.reference_title)
            layout.addWidget(self.reference)
            self.reference_text = QLabel(
                f"Selected OCR (conf {reference_confidence}): {reference_text or '(no text)'}"
            )
            self.reference_text.setWordWrap(True)
            self.reference_text.setStyleSheet("font-family: monospace;")
            layout.addWidget(self.reference_text)

        live = self._pixmap(frame)
        scaled = live.scaled(640, 240, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.live_title = QLabel(f"Captured now — {live.width()}×{live.height()}:")
        layout.addWidget(self.live_title)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setPixmap(scaled)
        self.image.setFixedSize(scaled.size())
        layout.addWidget(self.image)

        self.text = QPlainTextEdit(text)
        self.text.setReadOnly(True)
        self.text.setMinimumHeight(70)
        self.text.setStyleSheet("font-family: monospace;")
        layout.addWidget(self.text)

        self.stats = QLabel(stats)
        self.stats.setWordWrap(True)
        self.stats.setStyleSheet("color: #8b93a1; font-family: monospace;")
        layout.addWidget(self.stats)

        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)

    @staticmethod
    def _pixmap(frame: np.ndarray) -> QPixmap:
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        height, width, _ = rgb.shape
        image = QImage(rgb.data, width, height, 3 * width, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(image)


class CropPreview(QDialog):
    def __init__(self, parent, title: str, full: QPixmap, crop: QPixmap, stats: str) -> None:
        super().__init__(parent)
        self.setWindowTitle("Region crop")
        self.resize(720, 640)
        layout = QVBoxLayout(self)

        self.title = QLabel(title)
        self.title.setStyleSheet("font-family: monospace;")
        layout.addWidget(self.title)

        layout.addWidget(QLabel("Selection on screen:"))
        self.full_label = QLabel()
        self.full_label.setAlignment(Qt.AlignCenter)
        scaled = full.scaled(700, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.full_label.setPixmap(scaled)
        self.full_label.setFixedSize(scaled.size())
        layout.addWidget(self.full_label)

        self.crop_title = QLabel(f"Cropped region — {crop.width()}×{crop.height()}:")
        layout.addWidget(self.crop_title)
        self.crop_label = QLabel()
        self.crop_label.setAlignment(Qt.AlignCenter)
        scaled = crop.scaled(700, 170, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.crop_label.setPixmap(scaled)
        self.crop_label.setFixedSize(scaled.size())
        layout.addWidget(self.crop_label)

        self.stats = QLabel(stats)
        self.stats.setStyleSheet("color: #8b93a1; font-family: monospace;")
        layout.addWidget(self.stats)

        row = QHBoxLayout()
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        layout.addLayout(row)

