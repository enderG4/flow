import numpy as np

from flow.vision.ocr import OcrOptions, read
from tests.helpers import render_text


def test_reads_rendered_text():
    img = render_text("DIAMOND 42")
    text = read(img, OcrOptions(preset="single-line")).upper()
    assert "DIAMOND" in text


def test_empty_image_returns_empty_string():
    blank = np.full((60, 200, 3), 255, dtype=np.uint8)
    assert read(blank).strip() == ""
