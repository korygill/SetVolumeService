"""Shared status for the HTTP page and the service loop."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone

_lock = threading.Lock()
_pulse = threading.Event()
_pulse_done = threading.Event()
_pulse_gate = threading.Lock()
_pulse_result: dict | None = None

_state: dict = {
    "running": False,
    "enforcing": False,
    "in_quiet_hours": None,
    "schedule": "",
    "quiet_level": 0,
    "interval_s": 60,
    "host": "",
    "port": 0,
    "last_volume": None,
    "last_applied": None,
    "last_cycle_utc": None,
    "last_ok_utc": None,
    "last_pulse_utc": None,
    "last_error": None,
    "cycles": 0,
    "applied": 0,
    "skipped": 0,
    "pulses": 0,
}


def snapshot() -> dict:
    with _lock:
        return dict(_state)


def update(**fields) -> None:
    with _lock:
        _state.update(fields)


def bump(name: str, n: int = 1) -> int:
    with _lock:
        value = int(_state.get(name) or 0) + n
        _state[name] = value
        return value


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def request_pulse() -> None:
    with _lock:
        _state["last_pulse_utc"] = utc_now_iso()
    _pulse_done.clear()
    _pulse.set()


def take_pulse() -> bool:
    if not _pulse.is_set():
        return False
    _pulse.clear()
    return True


def finish_pulse(result: dict) -> None:
    global _pulse_result
    _pulse_result = result
    _pulse_done.set()


def wait_for_pulse_or_timeout(seconds: float, stop: list[bool]) -> str:
    deadline = time.monotonic() + max(float(seconds), 0.0)
    while not stop[0]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return "timeout"
        if _pulse.wait(timeout=min(0.5, remaining)):
            return "pulse"
    return "stop"


def pulse_and_wait(timeout: float = 30.0) -> dict:
    with _pulse_gate:
        request_pulse()
        if not _pulse_done.wait(timeout):
            return {
                "ok": False,
                "error": f"timed out after {timeout:.0f}s",
            }
        return dict(_pulse_result or {})
