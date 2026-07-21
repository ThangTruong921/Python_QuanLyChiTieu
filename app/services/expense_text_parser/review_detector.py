"""Xac dinh need_review va review_reasons cho Expense Text Parser."""

from __future__ import annotations

from app.core.config import Settings
from app.domain.enums import ExpenseTextReviewReason


class ExpenseTextReviewDetector:
    """Ap dung rule need_review dua tren threshold cau hinh tap trung."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def detect(
        self,
        *,
        display_text: str,
        match_key: str,
        amount: int | None,
        amount_confidence: float,
        amount_status: str,
        amount_candidate_count: int,
        category: str | None,
        category_confidence: float,
        category_ambiguous: bool,
        note_value: str | None,
        overall_confidence: float,
    ) -> tuple[bool, list[str]]:
        settings = self._settings
        reasons: list[ExpenseTextReviewReason] = []

        if not display_text.strip():
            reasons.append(ExpenseTextReviewReason.EMPTY_TEXT)
        elif not match_key:
            reasons.append(ExpenseTextReviewReason.TEXT_TOO_NOISY)

        if amount is None:
            reasons.append(ExpenseTextReviewReason.AMOUNT_NOT_FOUND)
        elif amount_confidence < settings.text_review_amount_confidence_min:
            reasons.append(ExpenseTextReviewReason.AMOUNT_LOW_CONFIDENCE)

        if amount_candidate_count > 1:
            if amount_status == "summed":
                reasons.append(ExpenseTextReviewReason.MULTIPLE_AMOUNTS_FOUND)
            elif amount_status == "picked_best_of_multiple":
                reasons.append(ExpenseTextReviewReason.AMOUNT_AMBIGUOUS)

        if category is None:
            reasons.append(ExpenseTextReviewReason.CATEGORY_NOT_FOUND)
        else:
            if category_confidence < settings.text_review_category_confidence_min:
                reasons.append(ExpenseTextReviewReason.CATEGORY_LOW_CONFIDENCE)
            if category_ambiguous:
                reasons.append(ExpenseTextReviewReason.CATEGORY_AMBIGUOUS)

        if note_value is None:
            reasons.append(ExpenseTextReviewReason.NOTE_EMPTY)

        need_review = (
            bool(reasons) or overall_confidence < settings.text_review_overall_confidence_min
        )

        return need_review, [reason.value for reason in reasons]
