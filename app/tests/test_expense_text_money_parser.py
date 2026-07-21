"""Unit test cho ExpenseMoneyParser. Khong phu thuoc FastAPI."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.services.expense_text_parser.money_parser import ExpenseMoneyParser


@pytest.fixture(scope="module")
def parser() -> ExpenseMoneyParser:
    settings = get_settings()
    return ExpenseMoneyParser(settings, settings.config_data_dir / "money_patterns.json")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("100k", 100000),
        ("100 k", 100000),
        ("100 nghìn", 100000),
        ("100 ngàn", 100000),
        ("100 nghin", 100000),
        ("100 ngan", 100000),
        ("1tr", 1_000_000),
        ("1 tr", 1_000_000),
        ("1 triệu", 1_000_000),
        ("1 trieu", 1_000_000),
        ("1tr2", 1_200_000),
        ("1tr200", 1_200_000),
        ("1tr250", 1_250_000),
        ("1 triệu 200", 1_200_000),
        ("1 triệu 250", 1_250_000),
        ("1 triệu 2", 1_200_000),
        ("2tr5", 2_500_000),
        ("3tr5", 3_500_000),
        ("50k5", 50_500),
        ("35k5", 35_500),
        ("100.000", 100000),
        ("100,000", 100000),
        ("100 000", 100000),
        ("1.200.000", 1_200_000),
        ("1,200,000", 1_200_000),
        ("1 200 000", 1_200_000),
        ("100000đ", 100000),
        ("100.000 đồng", 100000),
        ("100000 vnd", 100000),
        ("1 củ", 1_000_000),
        ("2 củ", 2_000_000),
    ],
)
def test_all_required_money_formats(parser: ExpenseMoneyParser, text: str, expected: int) -> None:
    candidates = parser.find_candidates(text)
    assert len(candidates) == 1
    assert candidates[0].value == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1.5tr", 1_500_000),
        ("2,5tr", 2_500_000),
        ("1.25tr", 1_250_000),
        ("0.5tr", 500_000),
        ("2.5tr", 2_500_000),
        ("1.5 triệu", 1_500_000),
        ("1.5k", 1_500),
        ("2.5k", 2_500),
    ],
)
def test_decimal_amount_before_unit(parser: ExpenseMoneyParser, text: str, expected: int) -> None:
    """Bug da phat hien: '1.5tr' truoc day bi khop nham thanh '5tr' = 5tr
    (5_000_000) thay vi 1.5tr = 1_500_000, vi Tier A (so nguyen + don vi)
    khop truoc tren phan '5tr' con lai. Tier thap phan phai duoc thu truoc
    va tieu thu tron ven ca chuoi."""
    candidates = parser.find_candidates(text)
    assert len(candidates) == 1
    assert candidates[0].value == expected


def test_decimal_amount_does_not_leave_stray_match(parser: ExpenseMoneyParser) -> None:
    resolution = parser.resolve("mua đồ hết 1.5tr")
    assert resolution.status == "single"
    assert resolution.selected is not None
    assert resolution.selected.value == 1_500_000


def test_prefers_amount_with_currency_unit_over_bare_quantity(parser: ExpenseMoneyParser) -> None:
    resolution = parser.resolve("mua 2 hộp sữa 100k")
    assert resolution.selected is not None
    assert resolution.selected.value == 100000


def test_no_amount_found_returns_empty(parser: ExpenseMoneyParser) -> None:
    resolution = parser.resolve("mua đồ hết nhiều tiền")
    assert resolution.status == "not_found"
    assert resolution.selected is None


def test_multiple_amounts_with_connector_are_summed(parser: ExpenseMoneyParser) -> None:
    resolution = parser.resolve("ăn sáng 35k và cà phê 25k")
    assert resolution.status == "summed"
    assert resolution.selected is not None
    assert resolution.selected.value == 60000
    assert len(resolution.candidates) == 2


def test_amount_uses_int_not_float(parser: ExpenseMoneyParser) -> None:
    resolution = parser.resolve("ăn sáng 35k")
    assert isinstance(resolution.selected.value, int)
