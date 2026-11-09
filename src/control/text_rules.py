"""Text completeness and connective/filler verification rules."""

from pathlib import Path
from typing import List, Optional, Set
import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs" / "text_rules.yaml"


def load_text_rules(config_path: Optional[str | Path] = None) -> tuple[Set[str], Set[str]]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        # Fallback defaults if config file is missing
        return (
            {"aur", "ki", "toh", "to", "matlab", "lekin", "umm", "um", "uh", "haan", "phir", "ya"},
            {"kya", "kab", "kahan", "kaun", "kyun", "kaise", "kitna", "what", "where", "why", "how"}
        )
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    connectives = {c.lower().strip() for c in data.get("connectives", [])}
    question_words = {q.lower().strip() for q in data.get("question_words", [])}
    return connectives, question_words


_CACHED_RULES = None


def _get_rules(config_path: Optional[str | Path] = None) -> tuple[Set[str], Set[str]]:
    global _CACHED_RULES
    if config_path or _CACHED_RULES is None:
        rules = load_text_rules(config_path)
        if not config_path:
            _CACHED_RULES = rules
        return rules
    return _CACHED_RULES


def ends_mid_thought(transcript: str, config_path: Optional[str | Path] = None) -> bool:
    """Return True if transcript ends with a connective, filler, or incomplete thought."""
    if not transcript or not transcript.strip():
        return True
    
    raw = transcript.strip()
    # Check for hard full stop termination if clean
    ends_with_period = raw.endswith(".") or raw.endswith("!")
    
    tokens = [t.strip(".,?!;:-_ ") for t in raw.split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return True
    
    connectives, _ = _get_rules(config_path)
    last_word = tokens[-1].lower()
    
    if last_word in connectives:
        return True
    
    # If ended with explicit full-stop / exclamation mark and not a connective
    if ends_with_period:
        return False
        
    return False


def is_question(transcript: str, config_path: Optional[str | Path] = None) -> bool:
    """Return True if transcript represents a question."""
    if not transcript or not transcript.strip():
        return False
    
    raw = transcript.strip()
    if raw.endswith("?"):
        return True
    
    tokens = [t.strip(".,?!;:-_ ") for t in raw.split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return False
    
    _, question_words = _get_rules(config_path)
    # Question word at end or leading
    if tokens[-1].lower() in question_words:
        return True
    if tokens[0].lower() in question_words:
        return True
        
    return False


class TextRuleGate:
    """Maintained for backward compatibility."""
    def __init__(self, config_path: Optional[str | Path] = None):
        self.connectives, self.question_words = _get_rules(config_path)

    def is_incomplete(self, text: str) -> bool:
        return ends_mid_thought(text)
