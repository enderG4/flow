import sys

from PySide6.QtWidgets import QApplication

from flow.app.main_window import MainWindow
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.decide_image import DecideImageBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.key import KeyBlock
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.sleep import SleepBlock
from flow.blocks.start import StartBlock
from flow.blocks.wait import WaitBlock
from flow.engine.registry import BlockRegistry
from flow.persistence.config import load_config

CONFIG_PATH = "config.json"


def build_registry() -> BlockRegistry:
    registry = BlockRegistry()
    for block in (
        StartBlock(),
        ReadTextBlock(),
        WaitBlock(),
        SleepBlock(),
        DecideBlock(),
        DecideImageBlock(),
        ClickBlock(),
        KeyBlock(),
        ExitBlock(),
    ):
        registry.register(block)
    return registry


def self_test() -> int:
    import traceback
    from pathlib import Path

    from flow.persistence.config import AppConfig
    from flow.platform.factory import create_platform
    from flow.regions.model import Region
    from flow.vision.ocr import read_with_confidence, tessdata_dir

    lines = [
        f"python={sys.version.split()[0]} frozen={getattr(sys, 'frozen', False)}",
        f"tessdata={tessdata_dir()}",
    ]
    capture = backend = None
    try:
        capture, backend = create_platform(AppConfig())
        monitor = capture.monitor()
        lines.append(f"monitor={monitor}")
        lines.append(f"capture={type(capture).__name__}")
        frame = capture.grab(
            Region("test", "test", 0, 0, min(400, monitor.width), min(80, monitor.height))
        )
        text, confidence = read_with_confidence(frame)
        lines.append(f"frame={frame.shape} ocr={text!r} conf={confidence}")
        lines.append(f"input={type(backend).__name__}")
        lines.append("self-test OK")
        code = 0
    except Exception:
        lines.append(traceback.format_exc())
        code = 1
    finally:
        if capture is not None:
            capture.close()
        if backend is not None:
            backend.close()

    report = "\n".join(lines)
    try:
        Path("/tmp/flow-self-test.txt").write_text(report + "\n")
    except OSError:
        pass
    print(report)
    return code


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    app = QApplication(sys.argv)
    window = MainWindow(build_registry(), load_config(CONFIG_PATH))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
