"""SQLite database storage for turn-taking connectives, fillers, and discourse markers."""

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, List, Optional, Set

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path("data/lexicon.db")

INITIAL_SEEDS = [
    # Latin Hinglish connectives & conjunctions
    ("aur", "conjunction", "hi-en", "and"),
    ("ki", "subordinator", "hi-en", "that / whether"),
    ("ke", "postposition", "hi-en", "of / possessive"),
    ("toh", "discourse_particle", "hi-en", "then / so"),
    ("to", "discourse_particle", "hi-en", "then / so (variant)"),
    ("lekin", "conjunction", "hi-en", "but"),
    ("magar", "conjunction", "hi-en", "but"),
    ("par", "conjunction", "hi-en", "but / on"),
    ("kyunki", "conjunction", "hi-en", "because"),
    ("isliye", "conjunction", "hi-en", "therefore"),
    ("ya", "conjunction", "hi-en", "or"),
    ("warna", "conjunction", "hi-en", "otherwise"),
    ("agar", "subordinator", "hi-en", "if"),
    ("jab", "subordinator", "hi-en", "when"),
    ("tab", "conjunction", "hi-en", "then"),
    # Latin Hinglish fillers & thinking markers
    ("matlab", "filler", "hi-en", "I mean / filler"),
    ("woh", "filler_pronoun", "hi-en", "that / hesitation marker"),
    ("wo", "filler_pronoun", "hi-en", "that / hesitation marker (variant)"),
    ("mera", "possessive_incomplete", "hi-en", "my (trailing noun missing)"),
    ("meri", "possessive_incomplete", "hi-en", "my (trailing noun missing)"),
    ("mere", "possessive_incomplete", "hi-en", "my (trailing noun missing)"),
    ("umm", "filler", "universal", "hesitation vocalization"),
    ("uh", "filler", "universal", "hesitation vocalization"),
    ("uhm", "filler", "universal", "hesitation vocalization"),
    ("err", "filler", "universal", "hesitation vocalization"),
    # Devanagari equivalents
    ("और", "conjunction", "hi-IN", "and"),
    ("कि", "subordinator", "hi-IN", "that"),
    ("के", "postposition", "hi-IN", "of"),
    ("तो", "discourse_particle", "hi-IN", "then / so"),
    ("लेकिन", "conjunction", "hi-IN", "but"),
    ("मगर", "conjunction", "hi-IN", "but"),
    ("पर", "conjunction", "hi-IN", "but / on"),
    ("क्योंकि", "conjunction", "hi-IN", "because"),
    ("इसलिए", "conjunction", "hi-IN", "therefore"),
    ("या", "conjunction", "hi-IN", "or"),
    ("वरना", "conjunction", "hi-IN", "otherwise"),
    ("अगर", "subordinator", "hi-IN", "if"),
    ("मतलब", "filler", "hi-IN", "meaning / filler"),
    ("वह", "filler_pronoun", "hi-IN", "that / hesitation"),
    ("वो", "filler_pronoun", "hi-IN", "that / hesitation"),
    ("मेरा", "possessive_incomplete", "hi-IN", "my"),
    ("मेरी", "possessive_incomplete", "hi-IN", "my"),
    ("मेरे", "possessive_incomplete", "hi-IN", "my"),
]


class LexiconDatabase:
    """Manages the SQLite database of turn-taking connectives, fillers, and discourse markers."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        if str(db_path) == ":memory:":
            self.db_path = ":memory:"
        else:
            self.db_path = Path(db_path)
            if self.db_path.parent:
                self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        """Initialize table schema and seed defaults if empty."""
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS connectives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    token TEXT UNIQUE NOT NULL,
                    category TEXT NOT NULL DEFAULT 'connective',
                    language TEXT NOT NULL DEFAULT 'hi-en',
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur = conn.execute("SELECT COUNT(*) FROM connectives;")
            count = cur.fetchone()[0]
            if count == 0:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO connectives (token, category, language, notes)
                    VALUES (?, ?, ?, ?);
                    """,
                    INITIAL_SEEDS,
                )
                conn.commit()
                logger.info("Initialized Lexicon DB with %d seed connectives", len(INITIAL_SEEDS))

    def get_all_tokens(self, language: Optional[str] = None) -> Set[str]:
        """Fetch all connective tokens from the database, optionally filtered by language."""
        with self._connection() as conn:
            if language:
                cur = conn.execute(
                    "SELECT LOWER(token) FROM connectives WHERE language = ? OR language = 'universal';",
                    (language,),
                )
            else:
                cur = conn.execute("SELECT LOWER(token) FROM connectives;")
            return {row[0] for row in cur.fetchall()}

    def add_token(
        self,
        token: str,
        category: str = "connective",
        language: str = "hi-en",
        notes: str = "",
    ) -> bool:
        """Insert or update a token in the database."""
        token_clean = token.strip().lower()
        if not token_clean:
            return False
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO connectives (token, category, language, notes)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(token) DO UPDATE SET
                    category=excluded.category,
                    language=excluded.language,
                    notes=excluded.notes;
                """,
                (token_clean, category, language, notes),
            )
            conn.commit()
        return True

    def remove_token(self, token: str) -> bool:
        """Delete a token from the database."""
        with self._connection() as conn:
            cur = conn.execute(
                "DELETE FROM connectives WHERE LOWER(token) = ?;",
                (token.strip().lower(),),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_records(self) -> List[dict]:
        """List all entries as dictionaries."""
        with self._connection() as conn:
            cur = conn.execute("SELECT * FROM connectives ORDER BY language, category, token;")
            return [dict(row) for row in cur.fetchall()]
