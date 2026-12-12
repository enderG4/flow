import time

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QCheckBox, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from flow.regions.model import Region

ROW_H = 44


class MonitorPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.live = QCheckBox("Live OCR")
        self.live.setChecked(True)
        layout.addWidget(self.live)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Region", "OCR text", "Preview", "Age"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 76)
        self.table.setColumnWidth(2, 96)
        self.table.setColumnWidth(3, 44)
        self.table.verticalHeader().setDefaultSectionSize(ROW_H)
        layout.addWidget(self.table)
        self._rows: dict[str, int] = {}
        self._seen: dict[str, float] = {}

    def set_regions(self, regions: dict[str, Region]) -> None:
        self.table.setRowCount(0)
        self._rows.clear()
        self._seen.clear()
        for region_id, region in regions.items():
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(region.name))
            self.table.setItem(row, 1, QTableWidgetItem(""))
            self.table.setItem(row, 2, QTableWidgetItem(""))
            self.table.setItem(row, 3, QTableWidgetItem("—"))
            self._rows[region_id] = row

    def update_preview(self, region_id: str, frame: np.ndarray) -> None:
        row = self._rows.get(region_id)
        if row is None or frame is None or frame.size == 0:
            return
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        height, width, _ = rgb.shape
        image = QImage(rgb.data, width, height, 3 * width, QImage.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(image).scaled(92, ROW_H - 6, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        item = QTableWidgetItem()
        item.setIcon(QIcon(pixmap))
        self.table.setItem(row, 2, item)

    def update_text(self, region_id: str, text: str) -> None:
        row = self._rows.get(region_id)
        if row is None:
            return
        self._seen[region_id] = time.time()
        self.table.setItem(row, 1, QTableWidgetItem(text))
        self.table.setItem(row, 3, QTableWidgetItem("0s"))

    def tick(self) -> None:
        now = time.time()
        for region_id, row in self._rows.items():
            seen = self._seen.get(region_id)
            age = "—" if seen is None else f"{int(now - seen)}s"
            self.table.setItem(row, 3, QTableWidgetItem(age))
