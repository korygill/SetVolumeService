"""Windows master volume via Core Audio (pycaw).

Older pycaw: GetSpeakers() returns IMMDevice with Activate().
Current pycaw: GetSpeakers() returns AudioDevice with EndpointVolume.
"""

from __future__ import annotations

from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume


def _endpoint() -> IAudioEndpointVolume:
    speakers = AudioUtilities.GetSpeakers()
    wrapped = getattr(speakers, "EndpointVolume", None)
    if wrapped is not None:
        return wrapped
    interface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return interface.QueryInterface(IAudioEndpointVolume)


def get_volume_percent() -> int:
    """Current master volume, 0–100."""
    scalar = _endpoint().GetMasterVolumeLevelScalar()
    return int(round(float(scalar) * 100))


def set_volume_percent(level: int) -> None:
    """Set master volume. level must be 0–100."""
    if level < 0 or level > 100:
        raise ValueError("volume level must be 0–100")
    _endpoint().SetMasterVolumeLevelScalar(level / 100.0, None)
