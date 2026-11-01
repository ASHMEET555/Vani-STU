"""Unit tests for database-backed text rules and pace computation."""

import tempfile
from pathlib import Path
from src.control.lexicon_db import LexiconDatabase
from src.control.pace import calculate_speech_pace, compute_tts_speed
from src.control.text_rules import TextRuleGate


def test_lexicon_db_provenance_and_crud():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_lexicon.db"
        # Seeded automatically from data/external corpora and configs/default.yaml
        db = LexiconDatabase(db_path=db_path)

        tokens = db.get_all_tokens()
        assert len(tokens) > 0
        assert "aur" in tokens
        assert "lekin" in tokens

        # Check provenance tracking
        records = db.list_records()
        for r in records:
            assert "source_dataset" in r
            assert r["source_dataset"] != ""

        # Test adding custom verified entry
        db.add_token("phir", category="conjunction", source_dataset="external_test", notes="then")
        assert "phir" in db.get_all_tokens()

        # Gate integration
        gate = TextRuleGate(db=db)
        assert gate.is_incomplete("maine bola phir...")
        assert not gate.is_incomplete("maine bola poora ho gaya")

        # Remove token
        db.remove_token("phir")
        gate.reload()
        assert not gate.is_incomplete("maine bola phir")


def test_import_from_external_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_lexicon.db"
        txt_path = Path(tmpdir) / "verified_words.txt"
        db = LexiconDatabase(db_path=db_path, auto_seed=False)

        # Write sample verified external dataset file
        txt_path.write_text("kyunki\nmagar\nparantu\n", encoding="utf-8")

        count = db.import_from_file(txt_path, source_name="verified_corpus_repo")
        assert count == 3
        tokens = db.get_all_tokens()
        assert "kyunki" in tokens
        assert "magar" in tokens


def test_text_rule_incomplete():
    with tempfile.TemporaryDirectory() as tmpdir:
        gate = TextRuleGate(db_path=Path(tmpdir) / "test.db")
        assert gate.is_incomplete("Bhaiya mera refund status aur")
        assert gate.is_incomplete("Maine pay kiya lekin...")
        assert not gate.is_incomplete("Mera refund kab aayega?")
        assert not gate.is_incomplete("Check karke bataiye please.")


def test_pace_computation():
    wps = calculate_speech_pace("Bhaiya mera refund status update karo", 2000)
    assert round(wps, 1) == 3.0

    assert compute_tts_speed(3.0, wps_ref=2.8) == 1.07
    assert compute_tts_speed(6.0, wps_ref=2.8) == 1.15
    assert compute_tts_speed(1.0, wps_ref=2.8) == 0.85
