"""Quiet-hours window. Overnight wrap is allowed (23:00–06:00).

Cron is a poor fit here: two Jenkins lines were wrapping midnight.
Days + start + end is easier to read and to put in .env.
"""

from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

# Two-letter tokens as in VOLUME_DAYS=MoTuWeThFrSaSu (Monday=0).
DAY_TOKEN = {
    "MO": 0,
    "TU": 1,
    "WE": 2,
    "TH": 3,
    "FR": 4,
    "SA": 5,
    "SU": 6,
}


def parse_days(text: str) -> frozenset[int]:
    raw = "".join(text.split())
    if not raw:
        return frozenset(range(7))

    upper = raw.upper().replace(",", "")
    if len(upper) % 2 != 0:
        raise ValueError(
            f"VOLUME_DAYS {text!r} must be two-letter tokens, "
            "e.g. MoTuWeThFrSaSu"
        )

    days: set[int] = set()
    for index in range(0, len(upper), 2):
        token = upper[index : index + 2]
        if token not in DAY_TOKEN:
            raise ValueError(
                f"Unknown day token {token!r}. Use Mo Tu We Th Fr Sa Su."
            )
        days.add(DAY_TOKEN[token])
    return frozenset(days)


def parse_clock(text: str) -> time:
    raw = text.strip()
    if not raw:
        raise ValueError("empty time")
    if ":" in raw:
        hour_s, minute_s = raw.split(":", 1)
        hour = int(hour_s)
        minute = int(minute_s)
    else:
        hour = int(raw)
        minute = 0
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        raise ValueError(f"invalid time {text!r}")
    return time(hour, minute)


def _as_minutes(clock: time) -> int:
    return clock.hour * 60 + clock.minute


class QuietWindow:
    """True when local (or VOLUME_TZ) time is on an enabled day inside [start, end)."""

    def __init__(
        self,
        days: frozenset[int],
        start: time,
        end: time,
        tz_name: str = "",
    ) -> None:
        self.days = days
        self.start = start
        self.end = end
        self.tz_name = tz_name.strip()

    @classmethod
    def from_env(
        cls,
        days_text: str,
        start_text: str,
        end_text: str,
        tz_name: str = "",
    ) -> QuietWindow:
        return cls(
            parse_days(days_text),
            parse_clock(start_text),
            parse_clock(end_text),
            tz_name,
        )

    def now(self, when: datetime | None = None) -> datetime:
        if self.tz_name:
            zone = ZoneInfo(self.tz_name)
            return when.astimezone(zone) if when else datetime.now(zone)
        if when is not None:
            return when if when.tzinfo else when.astimezone()
        return datetime.now().astimezone()

    def covers(self, when: datetime | None = None) -> bool:
        moment = self.now(when)
        if moment.weekday() not in self.days:
            # Overnight window: 23:00 Friday continues into Saturday morning.
            if self._wraps_midnight():
                previous = (moment.weekday() - 1) % 7
                if previous in self.days and _as_minutes(moment.time()) < _as_minutes(
                    self.end
                ):
                    return True
            return False
        return self._time_in_window(moment.time())

    def _wraps_midnight(self) -> bool:
        return _as_minutes(self.start) >= _as_minutes(self.end)

    def _time_in_window(self, clock: time) -> bool:
        now_m = _as_minutes(clock)
        start_m = _as_minutes(self.start)
        end_m = _as_minutes(self.end)
        if start_m < end_m:
            return start_m <= now_m < end_m
        return now_m >= start_m or now_m < end_m

    def describe(self) -> str:
        names = "MoTuWeThFrSaSu"
        enabled = "".join(
            names[index * 2 : index * 2 + 2]
            for index in range(7)
            if index in self.days
        )
        tz = self.tz_name or "local"
        return (
            f"{enabled} {self.start.strftime('%H:%M')}"
            f"–{self.end.strftime('%H:%M')} {tz}"
        )
