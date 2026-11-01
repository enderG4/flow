from flow.app.region_picker import overlay_rect


def test_overlay_rect_normalizes_drag():
    assert overlay_rect(50, 60, 10, 20) == (10, 20, 40, 40)
    assert overlay_rect(10, 20, 10, 20) == (10, 20, 0, 0)
