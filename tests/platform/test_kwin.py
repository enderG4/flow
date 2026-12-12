from flow.platform.factory import choose_capture_backend
from flow.platform.wayland.capture_kwin import frame_from_bytes


def test_frame_from_bytes_swaps_rgb_to_bgr():
    data = bytes([1, 2, 3, 255, 4, 5, 6, 255])
    frame = frame_from_bytes(data, 2, 1, 8)
    assert frame.shape == (1, 2, 3)
    assert frame[0, 0].tolist() == [3, 2, 1]
    assert frame[0, 1].tolist() == [6, 5, 4]


def test_frame_from_bytes_ignores_stride_padding():
    data = bytes([1, 2, 3, 255, 4, 5, 6, 255, 9, 9, 9, 9])
    frame = frame_from_bytes(data, 2, 1, 12)
    assert frame.shape == (1, 2, 3)
    assert frame[0, 1].tolist() == [6, 5, 4]


def test_choose_capture_backend():
    assert choose_capture_backend("auto", True) == "kwin"
    assert choose_capture_backend("auto", False) == "portal"
    assert choose_capture_backend("portal", True) == "portal"
    assert choose_capture_backend("kwin", False) == "kwin"
