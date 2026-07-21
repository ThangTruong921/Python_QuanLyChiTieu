"""Unit test cho ExpenseTextNormalizer. Khong phu thuoc FastAPI."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.services.expense_text_parser.text_normalizer import (
    ExpenseTextNormalizer,
    build_match_key,
)


@pytest.fixture(scope="module")
def normalizer() -> ExpenseTextNormalizer:
    settings = get_settings()
    return ExpenseTextNormalizer(settings.config_data_dir / "typo_correction_rules.json")


def test_display_text_trims_and_collapses_whitespace(normalizer: ExpenseTextNormalizer) -> None:
    result = normalizer.normalize("   chuyển   tiền ăn  100k ")
    assert result.display_text == "chuyển tiền ăn 100k"


def test_display_text_preserves_diacritics_and_case(normalizer: ExpenseTextNormalizer) -> None:
    result = normalizer.normalize("Chuyển tiền ăn 100k")
    assert result.display_text == "Chuyển tiền ăn 100k"


def test_match_key_strips_accents_and_lowercases(normalizer: ExpenseTextNormalizer) -> None:
    result = normalizer.normalize("Chuyển tiền ăn 100k")
    assert result.match_key == "chuyen tien an 100k"


def test_match_key_keeps_digits() -> None:
    assert build_match_key("mua sữa cho con 300k") == "mua sua cho con 300k"


def test_match_key_removes_punctuation() -> None:
    assert build_match_key("đi chợ, hết 450.000!!") == "di cho het 450 000"


def test_display_text_removes_control_characters(normalizer: ExpenseTextNormalizer) -> None:
    result = normalizer.normalize("mua thuốc\x00 250 nghìn")
    assert "\x00" not in result.display_text


def test_display_text_collapses_repeated_punctuation(normalizer: ExpenseTextNormalizer) -> None:
    result = normalizer.normalize("ăn sáng.... 35k")
    assert "...." not in result.display_text
