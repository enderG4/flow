import numpy as np
from PIL import Image, ImageDraw, ImageFont


def render_text(text: str, w: int = 400, h: int = 80) -> np.ndarray:
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=32)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((10, 10), text, fill="black", font=font)
    return np.array(img)[:, :, ::-1].copy()  # BGR
