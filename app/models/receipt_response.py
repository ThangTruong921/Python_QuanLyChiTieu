"""Response model cho API phan tich OCR hoa don."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel

from app.domain.enums import ExpenseCategory

T = TypeVar("T")


class ParsedField(BaseModel, Generic[T]):
    value: T | None
    confidence: float
    source_text: str | None = None


class MerchantResult(BaseModel):
    raw_name: str | None
    normalized_name: str | None
    confidence: float
    matched_by: str | None


class CategoryResult(BaseModel):
    code: ExpenseCategory | None
    name: str | None
    confidence: float
    matched_by: str | None
    matched_keywords: list[str] = []


class ReceiptAnalyzeResponse(BaseModel):
    request_id: str

    merchant: MerchantResult
    transaction_date: ParsedField[str]
    total_amount: ParsedField[int]
    note: ParsedField[str]
    category: CategoryResult

    overall_confidence: float
    need_review: bool
    review_reasons: list[str]

    normalized_text: str
    processing_time_ms: float


class ReceiptFeedbackResponse(BaseModel):
    request_id: str
    user_corrected: bool
    saved: bool
