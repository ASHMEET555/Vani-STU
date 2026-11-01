"""Text completeness and connective/filler verification rules backed by LexiconDatabase."""

from pathlib import Path
from typing import List, Optional, Set
from .lexicon_db import DEFAULT_DB_PATH, LexiconDatabase


class TextRuleGate:
    """
    Checks whether a recognized transcript ends with a connective, filler, or hesitation token.
    Sourced from an SQLite database (data/lexicon.db) or configurable tokens.
    """

    def __init__(
        self,
        db: Optional[LexiconDatabase] = None,
        db_path: Path | str = DEFAULT_DB_PATH,
        connectives: Optional[List[str] | Set[str]] = None,
        language: Optional[str] = None,
    ):
        self.language = language
        if connectives is not None:
            self.db = None
            self.connectives = {c.lower().strip() for c in connectives}
        else:
            self.db = db or LexiconDatabase(db_path=db_path)
            self.connectives = self.db.get_all_tokens(language=language)

    def reload(self):
        """Reload tokens from the underlying database."""
        if self.db is not None:
            self.connectives = self.db.get_all_tokens(language=self.language)

    def is_incomplete(self, text: str) -> bool:
        """
        Return True if the text ends with an incomplete connective, filler, or hesitation token.
        """
        if not text:
            return True

        tokens = [t.strip(".,?!;:-_ ") for t in text.strip().split()]
        tokens = [t for t in tokens if t]
        if not tokens:
            return True

        last_token = tokens[-1].lower()
        return last_token in self.connectives
