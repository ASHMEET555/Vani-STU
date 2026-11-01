"""Caller pace computation and TTS speed adaptation."""


def calculate_speech_pace(text: str, audio_duration_ms: float) -> float:
    """
    Calculate words-per-second (WPS) from transcript text and audio duration.
    """
    if audio_duration_ms <= 0:
        return 0.0
    words = [w for w in text.strip().split() if w]
    duration_sec = audio_duration_ms / 1000.0
    return len(words) / duration_sec


def compute_tts_speed(
    wps: float,
    wps_ref: float = 2.8,
    speed_min: float = 0.85,
    speed_max: float = 1.15,
) -> float:
    """
    Map caller's words-per-second to Timbre TTS speed clipped to [speed_min, speed_max].
    """
    if wps <= 0:
        return 1.0
    ratio = wps / wps_ref
    return max(speed_min, min(speed_max, round(ratio, 2)))
