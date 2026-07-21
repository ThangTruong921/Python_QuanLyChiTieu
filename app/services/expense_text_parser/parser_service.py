"""Orchestration cho Expense Text Parser.

Luong: validate (da lam o Pydantic) -> normalize -> parse money -> parse
category -> build note -> tinh confidence -> detect review -> luu bad
case (optional) -> tra response.

Khong phu thuoc truc tiep vao FastAPI: nhan/tra ve cac model Pydantic don
thuan va co the test doc lap bang pytest.
"""

from __future__ import annotations

import time

from app.core.config import Settings
from app.domain.constants import CATEGORY_DISPLAY_NAMES
from app.models.expense_text_request import ExpenseTextAnalyzeRequest
from app.models.expense_text_response import (
    AmountResult,
    CategoryResult,
    ExpenseTextAnalyzeResponse,
    NoteResult,
)
from app.repositories.expense_parse_feedback_repository import (
    ExpenseParseFeedbackRepository,
)
from app.services.expense_text_parser.category_classifier import ExpenseCategoryClassifier
from app.services.expense_text_parser.confidence_calculator import (
    ExpenseConfidenceCalculator,
)
from app.services.expense_text_parser.money_parser import ExpenseMoneyParser
from app.services.expense_text_parser.note_extractor import ExpenseNoteExtractor
from app.services.expense_text_parser.review_detector import ExpenseTextReviewDetector
from app.services.expense_text_parser.text_normalizer import ExpenseTextNormalizer


class ExpenseTextParserService:
    """Dieu phoi toan bo pipeline phan tich text tu do."""

    def __init__(
        self,
        settings: Settings,
        text_normalizer: ExpenseTextNormalizer,
        money_parser: ExpenseMoneyParser,
        category_classifier: ExpenseCategoryClassifier,
        note_extractor: ExpenseNoteExtractor,
        confidence_calculator: ExpenseConfidenceCalculator,
        review_detector: ExpenseTextReviewDetector,
        feedback_repository: ExpenseParseFeedbackRepository | None = None,
    ) -> None:
        self._settings = settings
        self._text_normalizer = text_normalizer
        self._money_parser = money_parser
        self._category_classifier = category_classifier
        self._note_extractor = note_extractor
        self._confidence_calculator = confidence_calculator
        self._review_detector = review_detector
        self._feedback_repository = feedback_repository

    async def analyze(
        self, request: ExpenseTextAnalyzeRequest
    ) -> ExpenseTextAnalyzeResponse:
        start = time.perf_counter()

        normalized = self._text_normalizer.normalize(request.text)

        money_resolution = self._money_parser.resolve(normalized.display_text)
        selected = money_resolution.selected
        amount_value = selected.value if selected else None
        amount_confidence = selected.confidence if selected else 0.0
        amount_source_text = selected.raw_text if selected else None

        category_candidate = self._category_classifier.classify(
            match_key=normalized.match_key
        )
        category_confidence = self._category_classifier.confidence_for(category_candidate)
        category_code = category_candidate.category
        category_name = CATEGORY_DISPLAY_NAMES.get(category_code) if category_code else None
        matched_keywords = [
            *category_candidate.matched_phrases,
            *category_candidate.matched_strong_keywords,
            *category_candidate.matched_medium_keywords,
            *category_candidate.matched_aliases,
        ]

        note_value, note_confidence = self._note_extractor.extract(
            display_text=normalized.display_text,
            money_candidates=money_resolution.candidates,
            category=category_code,
        )

        overall_confidence = self._confidence_calculator.calculate(
            amount_confidence=amount_confidence,
            category_confidence=category_confidence,
            note_confidence=note_confidence,
        )

        need_review, review_reasons = self._review_detector.detect(
            display_text=normalized.display_text,
            match_key=normalized.match_key,
            amount=amount_value,
            amount_confidence=amount_confidence,
            amount_status=money_resolution.status,
            amount_candidate_count=len(money_resolution.candidates),
            category=category_code,
            category_confidence=category_confidence,
            category_ambiguous=category_candidate.ambiguous,
            note_value=note_value,
            overall_confidence=overall_confidence,
        )

        processing_time_ms = round((time.perf_counter() - start) * 1000, 4)

        if self._feedback_repository is not None and (
            need_review
            or overall_confidence < self._settings.text_feedback_save_overall_confidence_max
        ):
            await self._feedback_repository.save_prediction(
                request_id=request.request_id,
                user_id=request.user_id,
                raw_text=request.text,
                normalized_text=normalized.match_key,
                predicted_category=category_code,
                predicted_amount=amount_value,
                predicted_note=note_value,
                category_confidence=category_confidence,
                amount_confidence=amount_confidence,
                note_confidence=note_confidence,
                overall_confidence=overall_confidence,
                matched_keywords=matched_keywords,
                need_review=need_review,
                review_reasons=review_reasons,
                client_platform=request.client_platform,
                client_version=request.client_version,
            )

        return ExpenseTextAnalyzeResponse(
            request_id=request.request_id,
            category=CategoryResult(
                code=category_code,
                name=category_name,
                confidence=category_confidence,
                matched_keywords=matched_keywords,
                matched_by=category_candidate.matched_by,
            ),
            amount=AmountResult(
                value=amount_value,
                currency="VND",
                confidence=amount_confidence,
                source_text=amount_source_text,
            ),
            note=NoteResult(value=note_value, confidence=note_confidence),
            normalized_text=normalized.match_key,
            overall_confidence=overall_confidence,
            need_review=need_review,
            review_reasons=review_reasons,
            processing_time_ms=processing_time_ms,
        )
