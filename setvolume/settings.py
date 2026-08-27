"""Paths and environment defaults."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PACKAGE_DIR.parent
load_dotenv(ROOT_DIR / ".env")

DEFAULT_LOG_DIR = ROOT_DIR / "logs"
DEFAULT_SERVICE_NAME = "SetVolume"
DEFAULT_DISPLAY_NAME = "Set volume (quiet hours)"
DEFAULT_HTTP_HOST = "127.0.0.1"
DEFAULT_HTTP_PORT = 7654
DEFAULT_INTERVAL = 60
DEFAULT_DAYS = "MoTuWeThFrSaSu"
DEFAULT_START = "23:00"
DEFAULT_END = "06:00"
DEFAULT_LEVEL = 0
DEFAULT_SNOOZE_MINUTES = 15
MAX_SNOOZE_MINUTES = 24 * 60
DEFAULT_LOG_RETAIN_DAYS = 4
DEFAULT_LOG_MAX_BYTES = 100_000
DEFAULT_LOG_MAX_LINES = 1000
DEFAULT_LOG_MAX_FILES = 40


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def int_env(name: str, default: int) -> int:
    raw = env(name, str(default))
    try:
        return int(raw)
    except ValueError:
        return default


def bool_env(name: str, default: bool = False) -> bool:
    raw = env(name, "1" if default else "0").strip().lower()
    return raw in ("1", "true", "yes", "on")
