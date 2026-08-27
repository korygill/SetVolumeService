"""Quiet-hours loop: check about once a minute and enforce the configured volume."""

from __future__ import annotations

import sys

from . import apply, http_app, log_policy, settings, state, volume
from .schedule import QuietWindow


def _window_from_settings() -> QuietWindow:
    return QuietWindow.from_env(
        settings.env("VOLUME_DAYS", settings.DEFAULT_DAYS),
        settings.env("VOLUME_START", settings.DEFAULT_START),
        settings.env("VOLUME_END", settings.DEFAULT_END),
        settings.env("VOLUME_TZ", ""),
    )


def _quiet_level() -> int:
    level = settings.int_env("VOLUME_LEVEL", settings.DEFAULT_LEVEL)
    return max(0, min(100, level))


def enforce_quiet(speak_change: bool) -> dict:
    level = _quiet_level()
    try:
        result = apply.apply_volume(level, speak_change=speak_change)
        fields = {
            "last_volume": result.get("to"),
            "last_error": None,
            "last_ok_utc": state.utc_now_iso(),
        }
        if result.get("changed"):
            fields["last_applied"] = level
        state.update(**fields)
        if result.get("changed"):
            state.bump("applied")
        else:
            state.bump("skipped")
        return result
    except Exception as exc:
        state.update(last_error=str(exc))
        print(f"Unable to set volume: {exc}", file=sys.stderr)
        return {"ok": False, "error": str(exc)}


def one_cycle(window: QuietWindow, force: bool, speak_change: bool) -> dict:
    state.bump("cycles")
    ignoring = state.expire_snooze()
    state.update(
        last_cycle_utc=state.utc_now_iso(),
        in_quiet_hours=window.covers(),
        last_volume=volume.get_volume_percent(),
        enforcing=True,
    )
    try:
        if force:
            return enforce_quiet(speak_change)
        if ignoring:
            state.bump("skipped")
            left = state.snapshot().get("snooze_remaining") or "a bit"
            print(f"Ignoring quiet hours ({left} left); leaving volume unchanged.")
            return {"ok": True, "changed": False, "reason": "ignoring"}
        if window.covers():
            return enforce_quiet(speak_change)
        state.bump("skipped")
        print("Outside quiet hours; leaving volume unchanged.")
        return {"ok": True, "changed": False, "reason": "outside_window"}
    finally:
        state.update(enforcing=False)
        log_policy.after_cycle()


def run(
    host: str,
    port: int,
    interval: int,
    speak_change: bool,
) -> int:
    stop = [False]
    log_policy.install_tees()
    log_policy.prune()
    window = _window_from_settings()
    level = _quiet_level()

    state.update(
        running=True,
        host=host,
        port=port,
        interval_s=interval,
        schedule=window.describe(),
        quiet_level=level,
        last_volume=volume.get_volume_percent(),
        in_quiet_hours=window.covers(),
    )
    http_app.start(host, port)
    print(
        f"Listening http://{host}:{port}/  "
        f"quiet {window.describe()} @ {level}%  "
        f"every {interval}s",
        file=sys.stderr,
    )

    try:
        while not stop[0]:
            pulsed = state.take_pulse()
            if pulsed:
                state.bump("pulses")
                result = one_cycle(window, force=True, speak_change=speak_change)
                state.finish_pulse(result)
            else:
                one_cycle(window, force=False, speak_change=speak_change)

            if state.wait_for_pulse_or_timeout(interval, stop) == "stop":
                break
    except KeyboardInterrupt:
        print("Stopping.", file=sys.stderr)
    finally:
        state.update(running=False, enforcing=False)
        state.finish_pulse({"ok": False, "error": "stopping"})
        log_policy.after_cycle()
    return 0
