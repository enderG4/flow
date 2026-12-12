import numpy as np
from PIL import Image


def downscale(img: np.ndarray, scale_pct: int) -> np.ndarray:
    """Shrink an image to scale_pct percent of its original size."""
    if scale_pct >= 100 or img.size == 0:
        return img
    height, width = img.shape[:2]
    if width == 0 or height == 0:
        return img
    new_w = max(1, round(width * scale_pct / 100.0))
    new_h = max(1, round(height * scale_pct / 100.0))
    if (new_w, new_h) == (width, height):
        return img
    return np.array(Image.fromarray(img).resize((new_w, new_h), Image.BILINEAR))
