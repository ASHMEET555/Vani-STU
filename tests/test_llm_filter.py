"""Unit tests for LLM filter and reply constraints."""

import pytest
from src.server.llm_adapter import (
    validate_and_filter_reply,
    count_sentences,
    replace_digits_with_words,
    LLMAdapter,
)


def test_sentence_counting():
    assert count_sentences("Yeh pehla sentence hai. Yeh doosra sentence hai.") == 2
    assert count_sentences("Ek hi sentence hai yahan!") == 1
    assert count_sentences("Pehla. Doosra! Teesri line?") == 3
    assert count_sentences("") == 0


def test_digit_replacement_and_filtering():
    # Digits are converted
    text = "Aapka order 2 din mein aayega."
    filtered = validate_and_filter_reply(text)
    assert filtered is not None
    assert "2" not in filtered
    assert "do" in filtered


def test_rejection_of_excess_sentences():
    # 3 sentences should be rejected
    text = "Pehla sentence hai. Doosra sentence hai. Teesri baat yeh hai."
    assert validate_and_filter_reply(text) is None


def test_rejection_of_unconvertible_digits():
    # Complex digits or unmapped numbers (like 12345678) should be rejected
    text = "Aapka code 987654321 hai."
    assert validate_and_filter_reply(text) is None


def test_llm_adapter_scripted_fallback():
    adapter = LLMAdapter(live=False)
    reply, mode = adapter.generate_reply("Mera refund kab aayega?")
    assert mode == "scripted_fallback"
    assert "refund" in reply.lower()
    assert count_sentences(reply) <= 2
    assert not any(c.isdigit() for c in reply)
