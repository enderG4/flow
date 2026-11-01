from flow.app.main_window import MainWindow
from flow.engine.registry import BlockRegistry
from flow.persistence.config import AppConfig


def test_main_window_builds(qapp):
    w = MainWindow(BlockRegistry(), AppConfig())
    for attr in ("palette", "canvas", "inspector", "monitor_panel", "log_panel", "run_bar"):
        assert hasattr(w, attr)
    w.show_status("ready")
