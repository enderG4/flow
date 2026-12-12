import numpy as np

from flow.vision.ocr import OcrOptions, read, read_with_confidence
from flow.vision.preprocess import preprocess
from tests.helpers import render_text


def test_reads_rendered_text():
    img = render_text("DIAMOND 42")
    text = read(img, OcrOptions(preset="single-line")).upper()
    assert "DIAMOND" in text


def test_empty_image_returns_empty_string():
    blank = np.full((60, 200, 3), 255, dtype=np.uint8)
    assert read(blank).strip() == ""


def test_bundled_tessdata_used_when_env_unset(monkeypatch):
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)
    img = render_text("DIAMOND 42")
    text = read(img, OcrOptions(preset="single-line")).upper()
    assert "DIAMOND" in text


def test_raw_preset_skips_threshold_and_upscales_3x():
    blank = np.full((10, 10, 3), 128, dtype=np.uint8)
    out = preprocess(blank, "raw")
    assert out.shape == (30, 30)
    assert set(np.unique(out)) == {128}


def test_uniform_dark_region_returns_empty_not_garbage():
    dark = np.full((30, 300, 3), 2, dtype=np.uint8)
    text, confidence = read_with_confidence(dark)
    assert text == ""
    assert confidence == 0


def test_confidence_reported_for_real_text():
    text, confidence = read_with_confidence(render_text("DIAMOND 42"), OcrOptions(preset="single-line"))
    assert "DIAMOND" in text.upper()
    assert confidence >= 20
