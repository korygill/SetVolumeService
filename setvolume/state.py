"""Shared status for the HTTP page and the service loop."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

from . import settings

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
    "snoozes": 0,
    "snooze_until_utc": None,
}


def _parse_until(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        until = datetime.fromisoformat(iso)
    except ValueError:
        return None
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    return until


def _remaining_s(iso: str | None) -> int:
    until = _parse_until(iso)
    if until is None:
        return 0
    return max(0, int((until - datetime.now(timezone.utc)).total_seconds()))


def format_remaining(seconds: int) -> str:
    if seconds <= 0:
        return ""
    hours, rem = divmod(int(seconds), 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if hours:
        parts.append(f"{hours} hr")
    if minutes:
        parts.append(f"{minutes} min")
    if not hours and not minutes:
        parts.append(f"{secs} sec")
    return " ".join(parts)


def snooze_view(until_iso: str | None = None) -> dict:
    if until_iso is None:
        with _lock:
            until_iso = _state.get("snooze_until_utc")
    remaining = _remaining_s(until_iso)
    until = _parse_until(until_iso) if remaining > 0 else None
    return {
        "ignoring": remaining > 0,
        "snooze_until_utc": until.isoformat(timespec="seconds") if until else None,
        "snooze_until_local": until.astimezone().strftime("%H:%M") if until else "",
        "snooze_remaining_s": remaining,
        "snooze_remaining": format_remaining(remaining),
        "snooze_minutes": settings.int_env(
            "VOLUME_SNOOZE_MINUTES", settings.DEFAULT_SNOOZE_MINUTES
        ),
    }


def snapshot() -> dict:
    with _lock:
        data = dict(_state)
    data.update(snooze_view(data.get("snooze_until_utc")))
    return data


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


def expire_snooze() -> bool:
    """Clear an elapsed ignore. True if a snooze is still active."""
    with _lock:
        iso = _state.get("snooze_until_utc")
    if _remaining_s(iso) > 0:
        return True
    if iso:
        update(snooze_until_utc=None)
    return False


def start_snooze(minutes: int) -> dict:
    """Ignore auto-enforce for N minutes from now. minutes<=0 clears it."""
    try:
        minutes = int(minutes)
    except (TypeError, ValueError):
        minutes = settings.int_env(
            "VOLUME_SNOOZE_MINUTES", settings.DEFAULT_SNOOZE_MINUTES
        )
    if minutes <= 0:
        update(snooze_until_utc=None)
        data = snapshot()
        data["ok"] = True
        return data
    minutes = max(1, min(minutes, settings.MAX_SNOOZE_MINUTES))
    until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    with _lock:
        _state["snooze_until_utc"] = until.isoformat(timespec="seconds")
        _state["snoozes"] = int(_state.get("snoozes") or 0) + 1
    data = snapshot()
    data["ok"] = True
    return data


def pulse_and_wait(timeout: float = 30.0) -> dict:
    with _pulse_gate:
        request_pulse()
        if not _pulse_done.wait(timeout):
            return {
                "ok": False,
                "error": f"timed out after {timeout:.0f}s",
            }
        return dict(_pulse_result or {})
