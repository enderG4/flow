from pathlib import Path

from flow.persistence.config import AppConfig, load_config, save_config


def test_defaults_when_missing(tmp_path: Path):
    cfg = load_config(tmp_path / "none.json")
    assert cfg.backend is None and cfg.kill_key == "F12"


def test_round_trip(tmp_path: Path):
    p = tmp_path / "c.json"
    save_config(AppConfig(backend="wayland", portal_restore_token="abc"), p)
    assert load_config(p).portal_restore_token == "abc"
