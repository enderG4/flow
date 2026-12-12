import numpy as np
from PySide6.QtGui import QPixmap

from flow.app.region_picker import RegionPicker, overlay_rect
from flow.engine.graph import MonitorInfo


def test_overlay_rect_normalizes_drag():
    assert overlay_rect(50, 60, 10, 20) == (10, 20, 40, 40)
    assert overlay_rect(10, 20, 10, 20) == (10, 20, 0, 0)


def test_crop_rect_scales_overlay_to_pixmap(qapp):
    picker = RegionPicker(None)
    picker._last_pixmap = QPixmap(400, 200)
    rect = picker._crop_rect((10, 20, 100, 50), 200, 100)
    assert (rect.x(), rect.y(), rect.width(), rect.height()) == (20, 40, 200, 100)


def test_crop_preview_returns_full_frame_and_crop(qapp):
    picker = RegionPicker(None)
    picker._last_pixmap = QPixmap(400, 200)
    picker._last_result = (10, 20, 100, 50)
    picker._last_overlay = (200, 100)
    full, crop = picker.crop_preview_pixmaps()
    assert full.size().width() == 400
    assert crop.size().width() == 200
    assert crop.size().height() == 100


def test_crop_frame_matches_selection(qapp):
    picker = RegionPicker(None)
    picker._last_pixmap = QPixmap(400, 200)
    picker._last_frame = np.zeros((200, 400, 3), dtype=np.uint8)
    picker._last_result = (10, 20, 100, 50)
    picker._last_overlay = (200, 100)
    crop = picker.crop_frame()
    assert crop.shape == (100, 200, 3)


def test_pick_region_converts_xywh_to_corners(qapp):
    picker = RegionPicker(None)
    picker._run = lambda pick_point: ((100, 200, 50, 40), 1000, 800, MonitorInfo("m", 0, 0, 1000, 800))
    region = picker.pick_region()
    assert (region.x, region.y, region.w, region.h) == (100, 200, 50, 40)
