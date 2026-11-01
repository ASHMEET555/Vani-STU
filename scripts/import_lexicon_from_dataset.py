"""Import connectives, discourse markers, or stopwords from Kaggle/HuggingFace datasets into LexiconDatabase."""

import argparse
import csv
import logging
import sys
from pathlib import Path
from typing import Optional, Set

# Add workspace to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.control.lexicon_db import DEFAULT_DB_PATH, LexiconDatabase

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Linguistic classification sets for Hinglish conversational turn-taking
DISCOURSE_CONJUNCTIONS = {
    "aur", "tatha", "evam", "va", "ya", "athva", "lekin", "magar", "kintu", "parantu",
    "par", "kyunki", "kyonki", "chunki", "isliye", "ataeva", "warna", "agar", "yadi",
    "jab", "tab", "toh", "to", "so", "phir", "fir", "halanki", "yadyapi", "tathapi",
    "baad", "pehle", "ispar", "jispar", "jisse", "isse"
}

DISCOURSE_SUBORDINATORS = {
    "ki", "joki", "jisne", "jisko", "jismein", "jispe", "jahan", "jaisa", "jaise", "jitna"
}

DISCOURSE_FILLERS = {
    "matlab", "woh", "wo", "umm", "um", "uh", "uhm", "err", "ah", "arre", "arey",
    "acha", "achha", "dekho", "suno", "basically", "actually", "like", "you-know"
}

DISCOURSE_POSSESSIVES_INCOMPLETE = {
    "mera", "meri", "mere", "apna", "apni", "apne", "tera", "teri", "tere", "unka", "unki", "unke"
}


def filter_turn_taking_tokens(raw_tokens: Set[str]) -> list[tuple[str, str, str, str]]:
    """
    Filter raw stop words (from Kaggle or external corpora) into categorized
    turn-taking incomplete markers.
    Excludes terminal copulas/auxiliaries (e.g., 'hai', 'tha', 'hoga', 'diya')
    which represent valid turn completions.
    """
    records = []
    for raw in raw_tokens:
        token = raw.strip().lower()
        if not token or len(token) > 20:
            continue

        if token in DISCOURSE_CONJUNCTIONS:
            records.append((token, "conjunction", "hi-en", "Kaggle/Open corpus connective"))
        elif token in DISCOURSE_SUBORDINATORS:
            records.append((token, "subordinator", "hi-en", "Kaggle/Open corpus subordinator"))
        elif token in DISCOURSE_FILLERS:
            records.append((token, "filler", "hi-en", "Kaggle/Open corpus conversational filler"))
        elif token in DISCOURSE_POSSESSIVES_INCOMPLETE:
            records.append((token, "possessive_incomplete", "hi-en", "Kaggle/Open corpus possessive marker"))

    return records


def import_from_csv_or_txt(
    file_path: Path,
    db: LexiconDatabase,
    column_name: Optional[str] = None,
    filter_connectives_only: bool = True,
):
    """Import word tokens from a Kaggle CSV or line-by-line TXT file."""
    if not file_path.exists():
        raise FileNotFoundError(f"Source file not found: {file_path}")

    raw_tokens: Set[str] = set()

    if file_path.suffix.lower() == ".csv":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            col_idx = 0
            if header and column_name and column_name in header:
                col_idx = header.index(column_name)
            for row in reader:
                if row and len(row) > col_idx:
                    raw_tokens.add(row[col_idx].strip().lower())
    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                word = line.strip().lower()
                if word:
                    raw_tokens.add(word)

    logger.info("Read %d raw tokens from %s", len(raw_tokens), file_path)

    if filter_connectives_only:
        categorized = filter_turn_taking_tokens(raw_tokens)
    else:
        categorized = [(t, "imported_corpus_token", "hi-en", "Imported from dataset") for t in raw_tokens]

    count = 0
    for token, category, lang, notes in categorized:
        if db.add_token(token, category=category, language=lang, notes=notes):
            count += 1

    logger.info("Successfully ingested %d turn-taking markers into %s", count, db.db_path)
    return count


def main():
    parser = argparse.ArgumentParser(description="Ingest Hinglish discourse markers from Kaggle or external corpora")
    parser.add_argument("--source", type=str, help="Path to Kaggle CSV or TXT file (e.g., stop_words_hinglish.csv)")
    parser.add_argument("--col", type=str, default=None, help="Column name if CSV")
    parser.add_argument("--db", type=str, default=str(DEFAULT_DB_PATH), help="Target SQLite database path")
    parser.add_argument("--include-all", action="store_true", help="Include all stopwords without connective filtering")
    args = parser.parse_args()

    db = LexiconDatabase(db_path=args.db)

    if args.source:
        import_from_csv_or_txt(
            Path(args.source),
            db=db,
            column_name=args.col,
            filter_connectives_only=not args.include_all,
        )
    else:
        print("\nUsage example:")
        print("  python scripts/import_lexicon_from_dataset.py --source data/kaggle_hinglish_stopwords.csv\n")
        print(f"Current database ({args.db}) has {len(db.get_all_tokens())} tokens loaded.")


if __name__ == "__main__":
    main()
