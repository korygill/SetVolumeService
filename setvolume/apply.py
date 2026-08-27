"""Apply a volume level, optionally speaking the change (same rules as the original CLI)."""

from __future__ import annotations

import time

from . import speech, volume


def apply_volume(level: int, speak_change: bool = True) -> dict:
    """
    Set the master volume to level (0–100).

    Speaks before lowering or changing a non-zero volume; if raising from mute,
    sets volume first so TTS can be heard. No-ops when already at level.
    """
    if level < 0 or level > 100:
        raise ValueError("volume level must be 0–100")

    current = volume.get_volume_percent()
    if current == level:
        print(f"Volume already {current}%; no change.")
        return {"ok": True, "changed": False, "from": current, "to": level}

    message = f"Setting volume from {current}% to {level}%"
    print(message)

    if speak_change and current == 0 and level > 0:
        volume.set_volume_percent(level)
        speech.speak(message)
        time.sleep(1)
        return {"ok": True, "changed": True, "from": current, "to": level}

    if speak_change and current > 0:
        speech.speak(message)
        time.sleep(1)

    volume.set_volume_percent(level)
    print(f"System volume set to {level}%.")
    return {"ok": True, "changed": True, "from": current, "to": level}
