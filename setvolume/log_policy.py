"""Rotate and prune service logs after a completed cycle, never mid-message."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import settings

LIVE_ERR = "service.err.log"
LIVE_OUT = "service.out.log"


def _limits() -> tuple[int, int, int, int]:
    return (
        settings.int_env("VOLUME_LOG_RETAIN_DAYS", settings.DEFAULT_LOG_RETAIN_DAYS),
        settings.int_env("VOLUME_LOG_MAX_BYTES", settings.DEFAULT_LOG_MAX_BYTES),
        settings.int_env("VOLUME_LOG_MAX_LINES", settings.DEFAULT_LOG_MAX_LINES),
        settings.int_env("VOLUME_LOG_MAX_FILES", settings.DEFAULT_LOG_MAX_FILES),
    )


def _count_lines(path: Path) -> int:
    count = 0
    with path.open("rb") as handle:
        for chunk in handle:
            count += chunk.count(b"\n")
    return count


def _over_limit(path: Path, max_bytes: int, max_lines: int) -> bool:
    if not path.is_file():
        return False
    size = path.stat().st_size
    if size >= max_bytes:
        return True
    if size == 0:
        return False
    return _count_lines(path) >= max_lines


def _archive_name(live: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    stem = live.name[:-4] if live.name.endswith(".log") else live.name
    return live.with_name(f"{stem}-{stamp}.log")


def rotate_if_needed(path: Path, max_bytes: int, max_lines: int) -> bool:
    if not _over_limit(path, max_bytes, max_lines):
        return False
    dest = _archive_name(path)
    try:
        os.replace(path, dest)
        return True
    except OSError:
        return False


def prune(log_dir: Path | None = None) -> int:
    log_dir = log_dir or settings.DEFAULT_LOG_DIR
    if not log_dir.is_dir():
        return 0

    retain_days, _max_bytes, _max_lines, max_files = _limits()
    cutoff = datetime.now(timezone.utc) - timedelta(days=retain_days)
    live_names = {LIVE_ERR, LIVE_OUT, "nssm.err.log", "nssm.out.log"}

    archives: list[Path] = []
    for path in log_dir.iterdir():
        if not path.is_file() or path.suffix != ".log":
            continue
        if path.name in live_names:
            continue
        if not path.name.startswith("service."):
            continue
        archives.append(path)

    removed = 0
    kept: list[tuple[float, Path]] = []
    for path in archives:
        mtime = path.stat().st_mtime
        stamp = datetime.fromtimestamp(mtime, tz=timezone.utc)
        if stamp < cutoff:
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
        else:
            kept.append((mtime, path))

    kept.sort()
    overflow = len(kept) - max_files
    if overflow > 0:
        for _mtime, path in kept[:overflow]:
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    return removed


class _Tee:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._fh = None
        path.parent.mkdir(parents=True, exist_ok=True)
        self._open()

    def _open(self) -> None:
        self._fh = self.path.open("a", encoding="utf-8", newline="\n")

    def write(self, text: str) -> int:
        if not text:
            return 0
        if self._fh is None:
            self._open()
        self._fh.write(text)
        self._fh.flush()
        return len(text)

    def flush(self) -> None:
        if self._fh is not None:
            self._fh.flush()

    def close(self) -> None:
        self.flush()
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def rotate_if_needed(self, max_bytes: int, max_lines: int) -> bool:
        self.flush()
        if self._fh is not None:
            self._fh.close()
            self._fh = None
        rotated = rotate_if_needed(self.path, max_bytes, max_lines)
        self._open()
        return rotated

    def isatty(self) -> bool:
        return False


_stderr_tee: _Tee | None = None
_stdout_tee: _Tee | None = None
_installed = False


def install_tees() -> None:
    global _stderr_tee, _stdout_tee, _installed
    if _installed:
        return
    log_dir = settings.DEFAULT_LOG_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    _stderr_tee = _Tee(log_dir / LIVE_ERR)
    _stdout_tee = _Tee(log_dir / LIVE_OUT)
    sys.stderr = _stderr_tee
    sys.stdout = _stdout_tee
    _installed = True


def after_cycle() -> None:
    _retain, max_bytes, max_lines, _max_files = _limits()
    if _stderr_tee is not None:
        _stderr_tee.rotate_if_needed(max_bytes, max_lines)
    if _stdout_tee is not None:
        _stdout_tee.rotate_if_needed(max_bytes, max_lines)
    prune()
