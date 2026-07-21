"""Request model cho Expense Text Parser (Version 1).

Client (iOS/Android) gui MOT chuoi text tu do (go tay hoac voice-to-text
da duoc client chuyen thanh text). Khong nhan anh, khong OCR block,
khong bounding box, khong OCR confidence.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

MAX_TEXT_LENGTH = 500


class ExpenseTextAnalyzeRequest(BaseModel):
    request_id: str = Field(min_length=1, max_length=64)
    user_id: str | None = Field(default=None, max_length=64)

    text: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)

    locale: str = "vi-VN"
    client_platform: str | None = Field(default=None, max_length=30)
    client_version: str | None = Field(default=None, max_length=30)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("text khong duoc rong hoac chi chua khoang trang")
        return stripped


class ExpenseTextFeedbackRequest(BaseModel):
    final_category: str | None = Field(default=None, max_length=30)
    final_amount: int | None = Field(default=None, ge=0)
    final_note: str | None = Field(default=None, max_length=500)
