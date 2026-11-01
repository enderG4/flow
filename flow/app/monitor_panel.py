import time

from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from flow.regions.model import Region


class MonitorPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Region", "OCR text", "Age"])
        self.table.horizontalHeader().setStretchLastSection(True)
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
            self.table.setItem(row, 2, QTableWidgetItem("—"))
            self._rows[region_id] = row

    def update_text(self, region_id: str, text: str) -> None:
        row = self._rows.get(region_id)
        if row is None:
            return
        self._seen[region_id] = time.time()
        self.table.setItem(row, 1, QTableWidgetItem(text))
        self.table.setItem(row, 2, QTableWidgetItem("0s"))

    def tick(self) -> None:
        now = time.time()
        for region_id, row in self._rows.items():
            seen = self._seen.get(region_id)
            age = "—" if seen is None else f"{int(now - seen)}s"
            self.table.setItem(row, 2, QTableWidgetItem(age))
