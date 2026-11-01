"""Import connectives and discourse markers from Kaggle or external corpora into LexiconDatabase.

No hardcoded word lists exist in this script. Data is read directly from external files
or downloaded from Kaggle using kagglehub.
"""

import argparse
import logging
import sys
from pathlib import Path

# Add workspace to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.control.lexicon_db import DEFAULT_DB_PATH, LexiconDatabase

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Ingest verified corpus tokens from Kaggle or external datasets")
    parser.add_argument("--source", type=str, help="Path to local external CSV or TXT file")
    parser.add_argument("--kaggle-dataset", type=str, help="Kaggle dataset handle (e.g. 'pranamshetty/stop-words-hinglish-for-nlp')")
    parser.add_argument("--col", type=str, default=None, help="Column name if CSV")
    parser.add_argument("--db", type=str, default=str(DEFAULT_DB_PATH), help="Target SQLite database path")
    parser.add_argument("--category", type=str, default="discourse_marker", help="Category tag for imported tokens")
    parser.add_argument("--lang", type=str, default="hi-en", help="Language code (e.g., 'hi-en', 'hi-IN')")
    args = parser.parse_args()

    db = LexiconDatabase(db_path=args.db)

    if args.kaggle_dataset:
        print(f"Downloading and importing from Kaggle: {args.kaggle_dataset}...")
        try:
            count = db.import_from_kaggle(args.kaggle_dataset, column_name=args.col)
            print(f"Successfully imported {count} tokens from Kaggle dataset: {args.kaggle_dataset}")
        except Exception as e:
            logger.error("Failed to import from Kaggle: %s", e)
            print(f"\n[Note] If Kaggle requires credentials, ensure KAGGLE_USERNAME and KAGGLE_KEY are set.")

    elif args.source:
        file_path = Path(args.source)
        count = db.import_from_file(
            file_path,
            source_name=f"file:{file_path.name}",
            category=args.category,
            language=args.lang,
            column_name=args.col,
        )
        print(f"Successfully imported {count} tokens from {file_path}")

    else:
        print("\nVerified sources currently in database:")
        records = db.list_records()
        sources = {}
        for r in records:
            src = r["source_dataset"]
            sources[src] = sources.get(src, 0) + 1
        for src, count in sources.items():
            print(f"  - {src}: {count} tokens")
        print(f"Total tokens in database ({args.db}): {len(records)}\n")


if __name__ == "__main__":
    main()
