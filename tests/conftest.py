import os
from pathlib import Path

_TESSDATA = Path(__file__).resolve().parent.parent / ".tessdata"
if _TESSDATA.is_dir():
    os.environ.setdefault("TESSDATA_PREFIX", str(_TESSDATA))
