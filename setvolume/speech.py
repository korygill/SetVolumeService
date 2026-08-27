"""Optional spoken confirmation. Missing voices or engines are not fatal."""

from __future__ import annotations

ZIRA_VOICE_ID = (
    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices\Tokens"
    r"\TTS_MS_EN-US_ZIRA_11.0"
)


def speak(text: str) -> bool:
    """Speak text. Returns False if TTS is unavailable."""
    try:
        import pyttsx3
    except ImportError:
        return False

    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 150)
        engine.setProperty("volume", 0.9)
        try:
            engine.setProperty("voice", ZIRA_VOICE_ID)
        except Exception:
            pass
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception:
        return False
