import threading

from PySide6.QtCore import QThread, Signal

from flow.vision.ocr import OcrOptions, read


class MonitorWorker(QThread):
    """Capture + OCR idle regions off the UI thread."""

    captured = Signal(str, object, str)
    failed = Signal(str, str)

    def __init__(self, capture, regions: dict, opts: OcrOptions, interval_ms: int = 750, parent=None) -> None:
        super().__init__(parent)
        self.capture = capture
        self.regions = dict(regions)
        self.opts = opts
        self.interval_ms = max(int(interval_ms), 50)
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            for region_id, region in list(self.regions.items()):
                if self._stop.is_set():
                    return
                try:
                    frame = self.capture.grab(region)
                    text = read(frame, self.opts)
                except Exception as exc:
                    self.failed.emit(region_id, str(exc))
                    continue
                self.captured.emit(region_id, frame, text)
            self._stop.wait(self.interval_ms / 1000.0)
