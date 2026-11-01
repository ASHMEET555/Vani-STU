"""Text completeness and connective/filler verification rules."""

from typing import List, Optional

# Default list of Hinglish connectives, fillers, and possessives that indicate
# an utterance was cut off mid-thought.
DEFAULT_CONNECTIVES = [
    "aur",
    "ki",
    "ke",
    "toh",
    "to",
    "lekin",
    "matlab",
    "woh",
    "mera",
    "meri",
    "mere",
    "umm",
    "uh",
    "ya",
    "par",
    "kyunki",
    "lekin",
    "isliye",
    "aur",
    "aur-kuch",
    # Devanagari equivalents if needed
    "और",
    "कि",
    "के",
    "तो",
    "लेकिन",
    "मतलब",
    "वह",
    "मेरा",
    "मेरी",
    "मेरे",
    "क्योंकि",
    "या",
]


class TextRuleGate:
    """Checks whether a recognized transcript ends with a connective or filler word."""

    def __init__(self, connectives: Optional[List[str]] = None):
        self.connectives = set(c.lower().strip() for c in (connectives or DEFAULT_CONNECTIVES))

    def is_incomplete(self, text: str) -> bool:
        """Return True if the text ends with an incomplete connective/filler."""
        if not text:
            return True
        tokens = [t.strip(".,?!;:-_ ") for t in text.strip().split()]
        tokens = [t for t in tokens if t]
        if not tokens:
            return True
        last_token = tokens[-1].lower()
        return last_token in self.connectives
