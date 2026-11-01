"""Turn-taking control, gatekeeper state machine, text rules, and pace adaptation."""

from .lexicon_db import LexiconDatabase
from .pace import calculate_speech_pace, compute_tts_speed
from .text_rules import TextRuleGate

__all__ = ["calculate_speech_pace", "compute_tts_speed", "TextRuleGate", "LexiconDatabase"]
