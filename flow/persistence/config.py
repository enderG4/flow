import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = "config.json"


@dataclass
class AppConfig:
    backend: str | None = None
    capture: str = "auto"
    ocr_preset: str = "auto"
    psm: int | None = None
    kill_key: str = "F12"
    run_key: str = "F5"
    portal_restore_token: str | None = None
    debug: bool = False
    monitor_ocr: bool = True
    countdown_s: float = 3.0


def load_config(path: Path) -> AppConfig:
    p = Path(path)
    if not p.exists():
        return AppConfig()
    data = json.loads(p.read_text())
    known = {f for f in AppConfig.__dataclass_fields__}
    return AppConfig(**{k: v for k, v in data.items() if k in known})


def save_config(cfg: AppConfig, path: Path) -> None:
    Path(path).write_text(json.dumps(asdict(cfg), indent=2))
