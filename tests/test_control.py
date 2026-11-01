"""Unit tests for text rules and pace computation."""

from src.control.pace import calculate_speech_pace, compute_tts_speed
from src.control.text_rules import TextRuleGate


def test_text_rule_incomplete():
    gate = TextRuleGate()
    assert gate.is_incomplete("Bhaiya mera refund status aur")
    assert gate.is_incomplete("Maine pay kiya lekin...")
    assert gate.is_incomplete("Payment ho gaya matlab?")
    assert not gate.is_incomplete("Mera refund kab aayega?")
    assert not gate.is_incomplete("Check karke bataiye please.")


def test_pace_computation():
    # 6 words in 2000 ms = 3.0 wps
    wps = calculate_speech_pace("Bhaiya mera refund status update karo", 2000)
    assert round(wps, 1) == 3.0

    # speed clipped to [0.85, 1.15]
    assert compute_tts_speed(3.0, wps_ref=2.8) == 1.07
    assert compute_tts_speed(6.0, wps_ref=2.8) == 1.15
    assert compute_tts_speed(1.0, wps_ref=2.8) == 0.85
