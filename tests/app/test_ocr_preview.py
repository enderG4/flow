import numpy as np
from PySide6.QtGui import QPixmap

from flow.app.ocr_preview import CropPreview, OcrPreview


def test_preview_builds(qapp):
    dialog = OcrPreview(None, "Region r1", np.zeros((10, 10, 3), dtype=np.uint8), "hello", 55, "conf 55")
    assert dialog.windowTitle() == "OCR preview"
    assert dialog.text.toPlainText() == "hello"
    assert "55" in dialog.stats.text()


def test_crop_preview_builds(qapp):
    dialog = CropPreview(None, "Region r1", QPixmap(100, 100), QPixmap(20, 10), "saved")
    assert dialog.windowTitle() == "Region crop"
    assert "saved" in dialog.stats.text()


def test_preview_shows_reference_ocr(qapp):
    dialog = OcrPreview(
        None,
        "t",
        np.zeros((10, 10, 3), dtype=np.uint8),
        "live",
        50,
        "s",
        reference=QPixmap(10, 10),
        reference_text="picked",
        reference_confidence=90,
    )
    assert "picked" in dialog.reference_text.text()
