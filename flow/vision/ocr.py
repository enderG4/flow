import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytesseract
from pytesseract import Output

from flow.vision.preprocess import preprocess, to_gray

_BUNDLED_TESSDATA = Path(__file__).resolve().parents[2] / ".tessdata"
MIN_CONFIDENCE = 20
BLANK_STD = 2.0
_FROZEN_TESSERACT_READY = False


@dataclass(frozen=True)
class OcrOptions:
    preset: str = "auto"
    psm: int | None = None


def tessdata_dir() -> Path | None:
    if not os.environ.get("TESSDATA_PREFIX") and _BUNDLED_TESSDATA.is_dir():
        os.environ["TESSDATA_PREFIX"] = str(_BUNDLED_TESSDATA)
    value = os.environ.get("TESSDATA_PREFIX")
    return Path(value) if value else None


def _prepare_frozen_tesseract() -> None:
    """PyInstaller puts its libs on LD_LIBRARY_PATH, which can break the host
    tesseract binary. Run it through a tiny wrapper that clears that variable."""
    global _FROZEN_TESSERACT_READY
    if _FROZEN_TESSERACT_READY:
        return
    _FROZEN_TESSERACT_READY = True
    if not getattr(sys, "frozen", False):
        return
    path = shutil.which("tesseract")
    if not path:
        return
    wrapper = Path(tempfile.gettempdir()) / "flow-tesseract.sh"
    try:
        wrapper.write_text(f'#!/bin/sh\nunset LD_LIBRARY_PATH\nexec "{path}" "$@"\n')
        wrapper.chmod(0o755)
        pytesseract.pytesseract.tesseract_cmd = str(wrapper)
    except OSError:
        pass


def read_with_confidence(img: np.ndarray, opts: OcrOptions = OcrOptions()) -> tuple[str, int]:
    tessdata_dir()
    _prepare_frozen_tesseract()
    psm = opts.psm if opts.psm is not None else (7 if opts.preset == "single-line" else 6)
    gray = to_gray(img)
    if gray.size == 0 or float(gray.std()) < BLANK_STD:
        return "", 0
    processed = preprocess(img, opts.preset)
    data = pytesseract.image_to_data(
        processed,
        config=f"--psm {psm}",
        output_type=Output.DICT,
        timeout=10,
    )
    words: list[str] = []
    confidences: list[int] = []
    for word, confidence in zip(data.get("text", []), data.get("conf", [])):
        word = str(word).strip()
        try:
            value = int(float(confidence))
        except (TypeError, ValueError):
            value = -1
        if word and value >= MIN_CONFIDENCE:
            words.append(word)
            confidences.append(value)
    text = " ".join(" ".join(words).split())
    confidence = int(round(sum(confidences) / len(confidences))) if confidences else 0
    return text, confidence


def read(img: np.ndarray, opts: OcrOptions = OcrOptions()) -> str:
    text, _ = read_with_confidence(img, opts)
    return text
