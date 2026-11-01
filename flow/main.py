import sys

from PySide6.QtWidgets import QApplication

from flow.app.main_window import MainWindow
from flow.blocks.click import ClickBlock
from flow.blocks.decide import DecideBlock
from flow.blocks.exit import ExitBlock
from flow.blocks.read_text import ReadTextBlock
from flow.blocks.start import StartBlock
from flow.blocks.wait import WaitBlock
from flow.engine.registry import BlockRegistry
from flow.persistence.config import load_config

CONFIG_PATH = "config.json"


def build_registry() -> BlockRegistry:
    registry = BlockRegistry()
    for block in (StartBlock(), ReadTextBlock(), WaitBlock(), DecideBlock(), ClickBlock(), ExitBlock()):
        registry.register(block)
    return registry


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow(build_registry(), load_config(CONFIG_PATH))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
