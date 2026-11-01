import numpy as np

from flow.regions.model import Region


def overlay_to_region(
    monitor, x0: int, y0: int, x1: int, y1: int, overlay_w: int, overlay_h: int
) -> Region:
    x = min(x0, x1)
    y = min(y0, y1)
    w = abs(x1 - x0)
    h = abs(y1 - y0)
    sx = monitor.width / overlay_w if overlay_w else 1.0
    sy = monitor.height / overlay_h if overlay_h else 1.0
    return Region(
        "picked",
        "picked",
        int(round(x * sx)),
        int(round(y * sy)),
        int(round(w * sx)),
        int(round(h * sy)),
    )
