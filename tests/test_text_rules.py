"""Unit tests for text_rules.py connectives, fillers and question detection."""

import pytest
from src.control.text_rules import ends_mid_thought, is_question


def test_connective_at_end_returns_true():
    assert ends_mid_thought("mujhe account check karna tha aur") is True
    assert ends_mid_thought("mera payment cancel ho gaya lekin") is True
    assert ends_mid_thought("mai bol raha tha ki") is True
    assert ends_mid_thought("haanji matlab") is True
    assert ends_mid_thought("ticket book ho gaya toh") is True
    assert ends_mid_thought("soch raha hu umm") is True
    assert ends_mid_thought("aur phir") is True


def test_full_stop_like_ending_returns_false():
    assert ends_mid_thought("mera naam Ramesh hai.") is False
    assert ends_mid_thought("payment successful ho chuka hai!") is False
    assert ends_mid_thought("the transaction was completed.") is False


def test_question_word_at_end_returns_true():
    assert is_question("aapka refund status kya") is True
    assert is_question("ye flight kab") is True
    assert is_question("mera parcel kahan") is True
    assert is_question("is this working?") is True


def test_empty_or_whitespace_handling():
    assert ends_mid_thought("") is True
    assert ends_mid_thought("   ") is True
    assert is_question("") is False
