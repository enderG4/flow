import numpy as np
from PIL import Image

PRESETS = ("auto", "single-line", "block", "light-on-dark", "raw")


def to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img
    return img[:, :, :3].mean(axis=2).astype(np.uint8)


def otsu_threshold(gray: np.ndarray) -> int:
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    total = gray.size
    sum_total = float(np.dot(np.arange(256), hist))
    sum_b = 0.0
    weight_b = 0.0
    best_var = 0.0
    threshold = 0
    for t in range(256):
        weight_b += hist[t]
        if weight_b == 0:
            continue
        weight_f = total - weight_b
        if weight_f == 0:
            break
        sum_b += t * hist[t]
        mean_b = sum_b / weight_b
        mean_f = (sum_total - sum_b) / weight_f
        var = weight_b * weight_f * (mean_b - mean_f) ** 2
        if var > best_var:
            best_var = var
            threshold = t
    return threshold


def preprocess(img: np.ndarray, preset: str = "auto") -> np.ndarray:
    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}")
    gray = to_gray(img)
    h, w = gray.shape
    resample = getattr(Image, "Resampling", Image).BICUBIC
    upscaled = np.array(Image.fromarray(gray).resize((w * 3, h * 3), resample))
    if preset == "raw":
        return upscaled
    if preset == "light-on-dark":
        upscaled = 255 - upscaled
    threshold = otsu_threshold(upscaled)
    return ((upscaled > threshold) * 255).astype(np.uint8)
