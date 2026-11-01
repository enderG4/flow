from dataclasses import dataclass

import numpy as np
import pytesseract

from flow.vision.preprocess import preprocess


@dataclass(frozen=True)
class OcrOptions:
    preset: str = "auto"
    psm: int | None = None


def read(img: np.ndarray, opts: OcrOptions = OcrOptions()) -> str:
    psm = opts.psm if opts.psm is not None else (7 if opts.preset == "single-line" else 6)
    processed = preprocess(img, opts.preset)
    text = pytesseract.image_to_string(processed, config=f"--psm {psm}")
    return " ".join(text.split())
