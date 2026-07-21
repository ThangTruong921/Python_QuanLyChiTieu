"""Unit test cho ExpenseNoteExtractor. Khong phu thuoc FastAPI."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.services.expense_text_parser.money_parser import ExpenseMoneyParser
from app.services.expense_text_parser.note_extractor import ExpenseNoteExtractor
from app.services.expense_text_parser.text_normalizer import ExpenseTextNormalizer


@pytest.fixture(scope="module")
def setup():
    settings = get_settings()
    normalizer = ExpenseTextNormalizer(settings.config_data_dir / "typo_correction_rules.json")
    money_parser = ExpenseMoneyParser(settings, settings.config_data_dir / "money_patterns.json")
    note_extractor = ExpenseNoteExtractor(settings)
    return normalizer, money_parser, note_extractor


@pytest.mark.parametrize(
    "text,expected_note",
    [
        ("chuyển tiền ăn 100k", "Chuyển tiền ăn"),
        ("đóng học cho con 3tr5", "Đóng học cho con"),
        ("mua thuốc 250 nghìn", "Mua thuốc"),
        ("trả tiền điện tháng này 1 triệu 250", "Trả tiền điện tháng này"),
        ("mua 2 hộp sữa 100k", "Mua 2 hộp sữa"),
    ],
)
def test_note_keeps_user_content_after_removing_amount(setup, text: str, expected_note: str) -> None:
    normalizer, money_parser, note_extractor = setup
    normalized = normalizer.normalize(text)
    resolution = money_parser.resolve(normalized.display_text)
    note, confidence = note_extractor.extract(
        display_text=normalized.display_text,
        money_candidates=resolution.candidates,
        category="food",
    )
    assert note == expected_note
    assert confidence > 0


def test_note_does_not_use_template_when_content_remains(setup) -> None:
    """Khong duoc tu dong doi 'chuyen tien an' thanh template 'Chi tieu an uong'."""
    normalizer, money_parser, note_extractor = setup
    normalized = normalizer.normalize("chuyển tiền ăn 100k")
    resolution = money_parser.resolve(normalized.display_text)
    note, _ = note_extractor.extract(
        display_text=normalized.display_text,
        money_candidates=resolution.candidates,
        category="food",
    )
    assert note == "Chuyển tiền ăn"
    assert note != "Chi tiêu ăn uống"


def test_note_falls_back_to_template_when_empty_after_removing_amount(setup) -> None:
    normalizer, money_parser, note_extractor = setup
    normalized = normalizer.normalize("35k")
    resolution = money_parser.resolve(normalized.display_text)
    note, confidence = note_extractor.extract(
        display_text=normalized.display_text,
        money_candidates=resolution.candidates,
        category="food",
    )
    assert note == "Chi tiêu ăn uống"
    assert confidence > 0


def test_note_is_none_when_empty_and_no_category(setup) -> None:
    normalizer, money_parser, note_extractor = setup
    normalized = normalizer.normalize("35k")
    resolution = money_parser.resolve(normalized.display_text)
    note, confidence = note_extractor.extract(
        display_text=normalized.display_text,
        money_candidates=resolution.candidates,
        category=None,
    )
    assert note is None
    assert confidence == 0.0
