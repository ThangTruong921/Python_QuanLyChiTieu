"""Integration test cho Expense Text Parser: 20 test case bat buoc (section 25)
chay qua ExpenseTextParserService, cong voi mot vai test qua FastAPI API.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.models.expense_text_request import ExpenseTextAnalyzeRequest
from app.services.expense_text_parser.category_classifier import (
    ExpenseCategoryClassifier,
)
from app.repositories.expense_category_rule_repository import (
    ExpenseCategoryRuleRepository,
)
from app.services.expense_text_parser.confidence_calculator import (
    ExpenseConfidenceCalculator,
)
from app.services.expense_text_parser.money_parser import ExpenseMoneyParser
from app.services.expense_text_parser.note_extractor import ExpenseNoteExtractor
from app.services.expense_text_parser.parser_service import ExpenseTextParserService
from app.services.expense_text_parser.review_detector import ExpenseTextReviewDetector
from app.services.expense_text_parser.text_normalizer import ExpenseTextNormalizer

@pytest.fixture(scope="module")
def service() -> ExpenseTextParserService:
    settings = get_settings()
    normalizer = ExpenseTextNormalizer(settings.config_data_dir / "typo_correction_rules.json")
    money_parser = ExpenseMoneyParser(settings, settings.config_data_dir / "money_patterns.json")
    category_repository = ExpenseCategoryRuleRepository(
        settings.config_data_dir / "category_rules.json",
        settings.config_data_dir / "text_aliases.json",
    )
    classifier = ExpenseCategoryClassifier(settings, category_repository)
    note_extractor = ExpenseNoteExtractor(settings)
    confidence_calculator = ExpenseConfidenceCalculator(settings)
    review_detector = ExpenseTextReviewDetector(settings)
    return ExpenseTextParserService(
        settings=settings,
        text_normalizer=normalizer,
        money_parser=money_parser,
        category_classifier=classifier,
        note_extractor=note_extractor,
        confidence_calculator=confidence_calculator,
        review_detector=review_detector,
        feedback_repository=None,
    )


# (text, expected_category, expected_amount, expected_note_or_None, expected_need_review_or_None)
CASES: list[tuple[str, str | None, int | None, str | None, bool | None]] = [
    ("chuyển tiền ăn 100k", "food", 100000, "Chuyển tiền ăn", False),
    ("ăn sáng 35k", "food", 35000, "Ăn sáng", None),
    ("đi chợ hết 450.000", "food", 450000, "Đi chợ hết", None),
    ("mua thuốc 250 nghìn", "health", 250000, "Mua thuốc", None),
    ("đi khám hết 1tr2", "health", 1200000, "Đi khám hết", None),
    ("đóng học cho con 3tr5", "children", 3500000, "Đóng học cho con", None),
    ("mua sữa cho con 300k", "children", 300000, "Mua sữa cho con", None),
    (
        "trả tiền điện tháng này 1 triệu 250",
        "utilities",
        1250000,
        "Trả tiền điện tháng này",
        None,
    ),
    ("đóng tiền mạng 300k", "utilities", 300000, None, None),
    ("mua nước uống 50k", "food", 50000, None, None),
    ("mua nồi cơm điện 1tr2", "home", 1200000, "Mua nồi cơm điện", None),
    ("tiền nhà tháng này 5tr", "home", 5000000, None, None),
    ("mua 2 hộp sữa 100k", "food", 100000, "Mua 2 hộp sữa", None),
    ("mua bỉm và sữa cho bé 500k", "children", 500000, "Mua bỉm và sữa cho bé", None),
    ("35k", None, 35000, None, True),
    ("mua đồ hết nhiều tiền", None, None, None, True),
    ("ăn sáng 35k và cà phê 25k", "food", 60000, None, True),
    ("đóng tiền nước 250k", "utilities", 250000, None, None),
    ("mua nước ngọt 120k", "food", 120000, None, None),
    ("mua đồ chơi cho con 450k", "children", 450000, None, None),
]


@pytest.mark.parametrize("text,category,amount,note,need_review", CASES)
@pytest.mark.asyncio
async def test_required_case(
    service: ExpenseTextParserService,
    text: str,
    category: str | None,
    amount: int | None,
    note: str | None,
    need_review: bool | None,
) -> None:
    request = ExpenseTextAnalyzeRequest(request_id="int-test", text=text)
    response = await service.analyze(request)

    assert response.category.code == category
    assert response.amount.value == amount
    if note is not None:
        assert response.note.value == note
    if need_review is not None:
        assert response.need_review == need_review


@pytest.mark.asyncio
async def test_case_15_flags_category_not_found(service: ExpenseTextParserService) -> None:
    request = ExpenseTextAnalyzeRequest(request_id="case15", text="35k")
    response = await service.analyze(request)
    assert "category_not_found" in response.review_reasons


@pytest.mark.asyncio
async def test_case_16_flags_amount_not_found(service: ExpenseTextParserService) -> None:
    request = ExpenseTextAnalyzeRequest(
        request_id="case16", text="mua đồ hết nhiều tiền"
    )
    response = await service.analyze(request)
    assert "amount_not_found" in response.review_reasons


@pytest.mark.asyncio
async def test_case_17_flags_multiple_amounts_found(service: ExpenseTextParserService) -> None:
    request = ExpenseTextAnalyzeRequest(
        request_id="case17", text="ăn sáng 35k và cà phê 25k"
    )
    response = await service.analyze(request)
    assert "multiple_amounts_found" in response.review_reasons


@pytest.mark.asyncio
async def test_amount_is_never_float(service: ExpenseTextParserService) -> None:
    request = ExpenseTextAnalyzeRequest(request_id="float-check", text="ăn sáng 35k")
    response = await service.analyze(request)
    assert isinstance(response.amount.value, int)


@pytest.mark.asyncio
async def test_confidence_never_reaches_1(service: ExpenseTextParserService) -> None:
    request = ExpenseTextAnalyzeRequest(request_id="conf-check", text="chuyển tiền ăn 100k")
    response = await service.analyze(request)
    assert response.overall_confidence < 1.0
    assert response.category.confidence < 1.0
    assert response.amount.confidence < 1.0


# ---------------------------------------------------------------------------
# API-level test (qua FastAPI TestClient).
# ---------------------------------------------------------------------------


def test_api_analyze_text_endpoint() -> None:
    from app.main import app

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/expenses/analyze-text",
            json={"request_id": "api-case-1", "text": "chuyển tiền ăn 100k"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["category"]["code"] == "food"
        assert body["amount"]["value"] == 100000
        assert body["note"]["value"] == "Chuyển tiền ăn"
        assert body["normalized_text"] == "chuyen tien an 100k"


def test_api_rejects_blank_text() -> None:
    from app.main import app

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/expenses/analyze-text",
            json={"request_id": "api-case-2", "text": "   "},
        )
        assert response.status_code == 422


def test_api_feedback_endpoint() -> None:
    from app.main import app

    with TestClient(app) as client:
        client.post(
            "/api/v1/expenses/analyze-text",
            json={"request_id": "api-case-3", "text": "35k"},
        )
        response = client.post(
            "/api/v1/expenses/api-case-3/feedback",
            json={"final_category": "food", "final_amount": 35000, "final_note": "An sang"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["user_corrected"] is True


def test_health_endpoint() -> None:
    from app.main import app

    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
