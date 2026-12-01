from __future__ import annotations

import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Final

APP_NAME: Final[str] = "Steam Download Speed Tester"
MIN_PYTHON: Final[tuple[int, int]] = (3, 10)

IS_FROZEN: Final[bool] = bool(getattr(sys, "frozen", False))
SOURCE_DIR: Final[Path] = Path(__file__).resolve().parent
RESOURCE_DIR: Final[Path] = Path(getattr(sys, "_MEIPASS", SOURCE_DIR)) if IS_FROZEN else SOURCE_DIR
DEFAULT_SERVERS_FILE: Final[Path] = RESOURCE_DIR / "servers.json"


def _platform_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "SteamDownloadSpeedTester"


DATA_DIR: Final[Path] = _platform_data_dir()
LOG_DIR: Final[Path] = DATA_DIR / "logs"
LOG_FILE: Final[Path] = LOG_DIR / "steam_speed_tester.log"
SETTINGS_FILE: Final[Path] = DATA_DIR / "settings.json"


SERVERS_FILE: Final[Path] = DATA_DIR / "servers.json" if IS_FROZEN else SOURCE_DIR / "servers.json"

DEFAULT_SETTINGS: Final[dict[str, Any]] = {
    "target_path": "",
    "duration_sec": 6.0,
    "repeats": 2,
    "connect_timeout": 8.0,
    "read_timeout": 15.0,
    "chunk_size_kb": 256,
    "write_to_disk": True,
    "repeat_until_duration": True,
    "parallel": False,
    "parallel_workers": 2,
    "retries": 2,
    "retry_backoff_sec": 1.0,
    "min_free_mb": 512,
    "window_geometry": "1240x860",
    "language": "en",
}


def ensure_directories() -> None:
    for path in (DATA_DIR, LOG_DIR):
        path.mkdir(parents=True, exist_ok=True)


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temp_path.write_text(text, encoding=encoding)
    os.replace(temp_path, path)


def load_settings() -> dict[str, Any]:
    result = dict(DEFAULT_SETTINGS)
    if not SETTINGS_FILE.exists():
        return result
    try:
        payload = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("settings.json must contain an object")
        result.update(payload)
    except (OSError, ValueError, TypeError) as exc:
        logging.getLogger(__name__).warning("Could not read settings: %s", exc)
    return result


def save_settings(settings: dict[str, Any]) -> None:
    ensure_directories()
    atomic_write_text(SETTINGS_FILE, json.dumps(settings, ensure_ascii=False, indent=2))


def setup_logging(verbose: bool = False) -> None:
    ensure_directories()
    root = logging.getLogger()
    if getattr(root, "_steam_speed_test_configured", False):
        return
    root.setLevel(logging.DEBUG if verbose else logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=2_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)
    root.addHandler(file_handler)


    if sys.stderr is not None:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        stream_handler.setLevel(logging.DEBUG if verbose else logging.INFO)
        root.addHandler(stream_handler)

    root._steam_speed_test_configured = True


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
