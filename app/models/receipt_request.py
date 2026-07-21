"""Request model cho API phan tich OCR hoa don.

Client gui du lieu OCR da thuc hien tren thiet bi, backend khong OCR lai
va khong tin hoan toan vao normalized_text tu client.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_RAW_TEXT_LENGTH = 20_000
MAX_BLOCKS = 500
MAX_BLOCK_TEXT_LENGTH = 500


class BoundingBox(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    width: float = Field(ge=0.0, le=1.0)
    height: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_bounds(self) -> "BoundingBox":
        if self.x + self.width > 1.0 + 1e-6:
            raise ValueError("bounding_box.x + width vuot qua 1.0")
        if self.y + self.height > 1.0 + 1e-6:
            raise ValueError("bounding_box.y + height vuot qua 1.0")
        return self


class OCRBlock(BaseModel):
    text: str = Field(max_length=MAX_BLOCK_TEXT_LENGTH)
    normalized_text: str | None = Field(default=None, max_length=MAX_BLOCK_TEXT_LENGTH)
    confidence: float = Field(ge=0.0, le=1.0)
    bounding_box: BoundingBox
    line_index: int | None = None


class ReceiptAnalyzeRequest(BaseModel):
    request_id: str = Field(min_length=1, max_length=64)
    user_id: str | None = Field(default=None, max_length=64)

    raw_text: str = Field(min_length=1, max_length=MAX_RAW_TEXT_LENGTH)
    normalized_text: str | None = Field(default=None, max_length=MAX_RAW_TEXT_LENGTH)
    blocks: list[OCRBlock] = Field(default_factory=list, max_length=MAX_BLOCKS)

    ocr_engine: str = Field(min_length=1, max_length=50)
    locale: str = "vi-VN"
    timezone: str = "Asia/Ho_Chi_Minh"

    image_width: int | None = Field(default=None, gt=0)
    image_height: int | None = Field(default=None, gt=0)

    client_platform: str | None = Field(default=None, max_length=30)
    client_version: str | None = Field(default=None, max_length=30)

    @field_validator("raw_text")
    @classmethod
    def raw_text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("raw_text khong duoc rong hoac chi chua khoang trang")
        return value


class ReceiptFeedbackRequest(BaseModel):
    final_category: str | None = Field(default=None, max_length=30)
    final_total: int | None = Field(default=None, ge=0)
    final_note: str | None = Field(default=None, max_length=255)
