"""API endpoint cho Expense Text Parser (khong OCR, khong hoa don).

Cac service/repository duoc khoi tao MOT LAN khi module duoc import (luc
app startup) - khong doc lai JSON hay tao lai regex trong tung request.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.expense_text_request import (
    ExpenseTextAnalyzeRequest,
    ExpenseTextFeedbackRequest,
)
from app.models.expense_text_response import (
    ExpenseTextAnalyzeResponse,
    ExpenseTextFeedbackResponse,
)
from app.repositories.expense_category_rule_repository import (
    ExpenseCategoryRuleRepository,
)
from app.repositories.expense_parse_feedback_repository import (
    ExpenseParseFeedbackRepository,
)
from app.services.expense_text_parser.category_classifier import (
    ExpenseCategoryClassifier,
)
from app.services.expense_text_parser.confidence_calculator import (
    ExpenseConfidenceCalculator,
)
from app.services.expense_text_parser.money_parser import ExpenseMoneyParser
from app.services.expense_text_parser.note_extractor import ExpenseNoteExtractor
from app.services.expense_text_parser.parser_service import ExpenseTextParserService
from app.services.expense_text_parser.review_detector import ExpenseTextReviewDetector
from app.services.expense_text_parser.text_normalizer import ExpenseTextNormalizer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/expenses", tags=["expense-text"])

# ---------------------------------------------------------------------------
# Singleton wiring: nap JSON / compile regex mot lan khi module duoc import.
# ---------------------------------------------------------------------------
_settings = get_settings()
_text_normalizer = ExpenseTextNormalizer(
    _settings.config_data_dir / "typo_correction_rules.json"
)
_money_parser = ExpenseMoneyParser(
    _settings, _settings.config_data_dir / "money_patterns.json"
)
_category_rule_repository = ExpenseCategoryRuleRepository(
    _settings.config_data_dir / "category_rules.json",
    _settings.config_data_dir / "text_aliases.json",
)
_category_classifier = ExpenseCategoryClassifier(_settings, _category_rule_repository)
_note_extractor = ExpenseNoteExtractor(_settings)
_confidence_calculator = ExpenseConfidenceCalculator(_settings)
_review_detector = ExpenseTextReviewDetector(_settings)
_feedback_repository = ExpenseParseFeedbackRepository(get_session_factory())

_parser_service = ExpenseTextParserService(
    settings=_settings,
    text_normalizer=_text_normalizer,
    money_parser=_money_parser,
    category_classifier=_category_classifier,
    note_extractor=_note_extractor,
    confidence_calculator=_confidence_calculator,
    review_detector=_review_detector,
    feedback_repository=_feedback_repository,
)


def get_parser_service() -> ExpenseTextParserService:
    return _parser_service


def get_feedback_repository() -> ExpenseParseFeedbackRepository:
    return _feedback_repository


@router.post("/analyze-text", response_model=ExpenseTextAnalyzeResponse)
async def analyze_text(
    request: ExpenseTextAnalyzeRequest,
    service: ExpenseTextParserService = Depends(get_parser_service),
) -> ExpenseTextAnalyzeResponse:
    response = await service.analyze(request)

    # Khong log raw text o production INFO - chi log metadata/metric.
    logger.info(
        "expense_text_analyze request_id=%s processing_time_ms=%.2f "
        "raw_text_length=%d normalized_text_length=%d amount_found=%s "
        "amount_confidence=%.2f category=%s category_confidence=%.2f "
        "overall_confidence=%.2f need_review=%s review_reasons=%s",
        response.request_id,
        response.processing_time_ms,
        len(request.text),
        len(response.normalized_text),
        response.amount.value is not None,
        response.amount.confidence,
        response.category.code,
        response.category.confidence,
        response.overall_confidence,
        response.need_review,
        response.review_reasons,
    )
    if _settings.log_raw_text_in_info:
        logger.debug("expense_text_analyze raw_text=%r", request.text)

    return response


@router.post(
    "/{request_id}/feedback", response_model=ExpenseTextFeedbackResponse
)
async def submit_feedback(
    request_id: str,
    feedback: ExpenseTextFeedbackRequest,
    repository: ExpenseParseFeedbackRepository = Depends(get_feedback_repository),
) -> ExpenseTextFeedbackResponse:
    user_corrected = await repository.save_user_correction(
        request_id=request_id,
        final_category=feedback.final_category,
        final_amount=feedback.final_amount,
        final_note=feedback.final_note,
    )
    return ExpenseTextFeedbackResponse(
        request_id=request_id, user_corrected=user_corrected, saved=True
    )
