"""Response model cho Expense Text Parser (Version 1)."""

from __future__ import annotations

from pydantic import BaseModel

from app.domain.enums import ExpenseCategory


class CategoryResult(BaseModel):
    code: ExpenseCategory | None
    name: str | None
    confidence: float
    matched_keywords: list[str] = []
    matched_by: str | None


class AmountResult(BaseModel):
    value: int | None
    currency: str
    confidence: float
    source_text: str | None


class NoteResult(BaseModel):
    value: str | None
    confidence: float


class ExpenseTextAnalyzeResponse(BaseModel):
    request_id: str

    category: CategoryResult
    amount: AmountResult
    note: NoteResult

    normalized_text: str
    overall_confidence: float

    need_review: bool
    review_reasons: list[str]

    processing_time_ms: float


class ExpenseTextFeedbackResponse(BaseModel):
    request_id: str
    user_corrected: bool
    saved: bool
