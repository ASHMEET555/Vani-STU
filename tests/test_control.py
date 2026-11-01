"""Unit tests for database-backed text rules and pace computation."""

import tempfile
from pathlib import Path
from scripts.import_lexicon_from_dataset import import_from_csv_or_txt
from src.control.lexicon_db import LexiconDatabase
from src.control.pace import calculate_speech_pace, compute_tts_speed
from src.control.text_rules import TextRuleGate


def test_lexicon_db_crud():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_lexicon.db"
        db = LexiconDatabase(db_path=db_path)

        # Check seeded count
        tokens = db.get_all_tokens()
        assert "aur" in tokens
        assert "lekin" in tokens
        assert "matlab" in tokens

        # Add custom token
        db.add_token("phir", category="conjunction", notes="then / next")
        assert "phir" in db.get_all_tokens()

        # Gate with this db
        gate = TextRuleGate(db=db)
        assert gate.is_incomplete("maine bola phir...")
        assert not gate.is_incomplete("maine bola khatam ho gaya")

        # Remove token
        db.remove_token("phir")
        gate.reload()
        assert not gate.is_incomplete("maine bola phir")


def test_text_rule_incomplete():
    with tempfile.TemporaryDirectory() as tmpdir:
        gate = TextRuleGate(db_path=Path(tmpdir) / "test.db")
        assert gate.is_incomplete("Bhaiya mera refund status aur")
        assert gate.is_incomplete("Maine pay kiya lekin...")
        assert gate.is_incomplete("Payment ho gaya matlab?")
        assert not gate.is_incomplete("Mera refund kab aayega?")
        assert not gate.is_incomplete("Check karke bataiye please.")


def test_import_from_kaggle_csv():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_lexicon.db"
        csv_path = Path(tmpdir) / "sample_kaggle_stopwords.csv"
        db = LexiconDatabase(db_path=db_path)

        # Write sample Kaggle style CSV with mix of conjunctions and terminal verbs
        csv_path.write_text("word\naur\nlekin\nhai\ntha\nkaro\nchunki\n", encoding="utf-8")

        count = import_from_csv_or_txt(csv_path, db=db, column_name="word")
        # chunki should be added, hai/tha/karo should NOT be classified as incomplete connectives
        tokens = db.get_all_tokens()
        assert "chunki" in tokens
        assert "hai" not in tokens  # terminal copula correctly excluded


def test_pace_computation():
    wps = calculate_speech_pace("Bhaiya mera refund status update karo", 2000)
    assert round(wps, 1) == 3.0

    assert compute_tts_speed(3.0, wps_ref=2.8) == 1.07
    assert compute_tts_speed(6.0, wps_ref=2.8) == 1.15
    assert compute_tts_speed(1.0, wps_ref=2.8) == 0.85
