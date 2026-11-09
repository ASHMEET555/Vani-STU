"""Constrained LLM adapter for VaniSTU server.

Connects to Ollama (qwen2.5:3b-instruct) if reachable; otherwise uses
scripted replay/fallback table in data/cache/llm/replies.json.
Enforces at most two sentences, no digits, plain punctuation, Hinglish.
"""

import json
import logging
from pathlib import Path
import re
from typing import Optional, Tuple
import urllib.request

logger = logging.getLogger(__name__)

DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[2] / "data" / "cache" / "llm" / "replies.json"

DIGIT_MAP = {
    "0": "shunya", "1": "ek", "2": "do", "3": "teen", "4": "char",
    "5": "paanch", "6": "chhah", "7": "saat", "8": "aath", "9": "nau",
    "10": "das", "20": "bees", "50": "pachaas", "100": "sau", "500": "paanch sau"
}


def count_sentences(text: str) -> int:
    """Count sentences ending in ., !, or ?."""
    clean = text.strip()
    if not clean:
        return 0
    # Split by period, exclamation, or question mark
    parts = re.split(r"[.!?]+", clean)
    sentences = [p.strip() for p in parts if p.strip()]
    return len(sentences)


def replace_digits_with_words(text: str) -> str:
    """Replace isolated digits with Hindi word equivalents where feasible."""
    result = text
    # Replace whole word numbers first
    for num_str, word in sorted(DIGIT_MAP.items(), key=lambda x: -len(x[0])):
        result = re.sub(rf"\b{num_str}\b", word, result)
    return result


def validate_and_filter_reply(reply: str) -> Optional[str]:
    """
    Validate reply constraints:
    - At most two sentences.
    - No digits (all digits stripped/converted).
    Returns filtered string if valid, or None if rejected.
    """
    if not reply or not reply.strip():
        return None

    # Replace digits
    filtered = replace_digits_with_words(reply.strip())

    # If any raw digit remains, reject
    if re.search(r"\d", filtered):
        logger.warning("Rejected LLM reply due to remaining digits: %s", filtered)
        return None

    # Check sentence count
    n_sentences = count_sentences(filtered)
    if n_sentences > 2 or n_sentences == 0:
        logger.warning("Rejected LLM reply due to sentence count (%d > 2): %s", n_sentences, filtered)
        return None

    return filtered


class LLMAdapter:
    """
    Provides constrained Hinglish replies via Ollama or cached scripted table.
    """

    def __init__(
        self,
        ollama_url: str = "http://localhost:11434",
        model: str = "qwen2.5:3b-instruct",
        cache_path: Optional[str | Path] = None,
        live: bool = False,
    ):
        self.ollama_url = ollama_url
        self.model = model
        self.cache_path = Path(cache_path) if cache_path else DEFAULT_CACHE_PATH
        self.live = live
        self.scripted_replies = self._load_cache()

    def _load_cache(self) -> dict:
        if not self.cache_path.exists():
            raise FileNotFoundError(f"Missing required LLM cache: {self.cache_path}")
        with open(self.cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_scripted_fallback(self, query: str) -> str:
        q = query.lower()
        for key in ["order", "delivery", "refund", "payment", "invoice", "password", "otp", "subscription", "account"]:
            if key in q and key in self.scripted_replies:
                return self.scripted_replies[key]
        return self.scripted_replies.get("default", "Ji bilkul, mai aapki sahayata karne ke liye taiyar hu. Kripya apni samasya batayein.")

    def generate_reply(self, query: str) -> Tuple[str, str]:
        """
        Generate a valid response.
        Returns (reply_text, mode_used), where mode_used is 'ollama_live' or 'scripted_fallback'.
        """
        if self.live:
            try:
                system_prompt = (
                    "You are a helpful customer support agent. Reply in Hinglish in at most two sentences. "
                    "Never use digits or numbers; write all numbers as words in Hinglish. Use plain punctuation."
                )
                payload = json.dumps({
                    "model": self.model,
                    "prompt": f"{system_prompt}\nUser: {query}\nAssistant:",
                    "stream": False,
                }).encode("utf-8")

                req = urllib.request.Request(
                    f"{self.ollama_url}/api/generate",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=3.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    raw_reply = data.get("response", "").strip()
                    filtered = validate_and_filter_reply(raw_reply)
                    if filtered:
                        return filtered, "ollama_live"
            except Exception as e:
                logger.info("Ollama unreachable or timed out (%s), falling back to scripted table.", e)

        # Replay / Scripted fallback
        fallback = self.get_scripted_fallback(query)
        return fallback, "scripted_fallback"
