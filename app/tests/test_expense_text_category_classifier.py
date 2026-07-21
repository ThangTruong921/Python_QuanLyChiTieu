"""Unit test cho ExpenseCategoryClassifier. Khong phu thuoc FastAPI."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.repositories.expense_category_rule_repository import (
    ExpenseCategoryRuleRepository,
)
from app.services.expense_text_parser.category_classifier import (
    ExpenseCategoryClassifier,
)
from app.services.expense_text_parser.text_normalizer import build_match_key


@pytest.fixture(scope="module")
def classifier() -> ExpenseCategoryClassifier:
    settings = get_settings()
    repository = ExpenseCategoryRuleRepository(
        settings.config_data_dir / "category_rules.json",
        settings.config_data_dir / "text_aliases.json",
    )
    return ExpenseCategoryClassifier(settings, repository)


@pytest.mark.parametrize(
    "text,expected_category",
    [
        ("chuyển tiền ăn 100k", "food"),
        ("ăn sáng 35k", "food"),
        ("mua sữa cho con 300k", "children"),
        ("mua nước uống 50k", "food"),
        ("mua nồi cơm điện 1tr2", "home"),
        ("mua nước ngọt 120k", "food"),
        ("tiền nhà tháng này 5tr", "home"),
        ("đóng tiền mạng 300k", "utilities"),
        ("mua thuốc 250 nghìn", "health"),
        ("35k", None),
    ],
)
def test_classify_category(
    classifier: ExpenseCategoryClassifier, text: str, expected_category: str | None
) -> None:
    match_key = build_match_key(text)
    result = classifier.classify(match_key=match_key)
    assert result.category == expected_category


def test_phrase_wins_over_conflicting_single_token(
    classifier: ExpenseCategoryClassifier,
) -> None:
    """'nuoc uong' (phrase, food) khong duoc phan loai nham utilities du co
    token 'nuoc' trung voi tu khoa utilities."""
    result = classifier.classify(match_key=build_match_key("mua nước uống 50k"))
    assert result.category == "food"


def test_token_boundary_avoids_false_substring_match(
    classifier: ExpenseCategoryClassifier,
) -> None:
    """'văn phòng' khong duoc tinh la khop voi keyword 'ăn' (chi la substring
    sau khi bo dau: 'van' chua 'an')."""
    result = classifier.classify(match_key=build_match_key("mua đồ văn phòng 50k"))
    assert result.category != "food"


def test_children_wins_over_food_for_sua_cho_con(
    classifier: ExpenseCategoryClassifier,
) -> None:
    result = classifier.classify(match_key=build_match_key("mua sữa cho con 300k"))
    assert result.category == "children"
    assert result.matched_by == "exact_phrase"
