"""Internal dataclass entities dung xuyen suot pipeline parser.

Cac entity nay khong phu thuoc FastAPI/Pydantic de co the test doc lap.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class OCRLine:
    """Mot dong da duoc gom tu 1 hoac nhieu OCR block cung hang."""

    line_index: int
    text: str
    normalized_text: str
    match_key: str
    block_indices: list[int]
    avg_confidence: float
    min_confidence: float
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    y_center: float

    @property
    def height(self) -> float:
        return max(self.y_max - self.y_min, 0.0)


@dataclass(slots=True)
class MoneyCandidate:
    """Mot ung vien so tien tim thay trong hoa don."""

    raw_text: str
    normalized_value: int
    line_index: int
    block_index: int | None
    y_position: float | None

    matched_positive_keywords: list[str] = field(default_factory=list)
    matched_negative_keywords: list[str] = field(default_factory=list)

    keyword_score: float = 0.0
    position_score: float = 0.0
    alignment_score: float = 0.0
    ocr_confidence_score: float = 0.0
    consistency_score: float = 0.0
    penalty_score: float = 0.0

    final_score: float = 0.0


@dataclass(slots=True)
class MerchantCandidate:
    """Mot ung vien ten merchant tim thay o cac dong dau hoa don."""

    raw_text: str
    normalized_text: str
    match_key: str
    line_index: int
    ocr_confidence: float
    heuristic_score: float


@dataclass(slots=True)
class MoneyExtractionResult:
    """Ket qua trich xuat so tien: danh sach candidate + so luong token
    "nghi ngo la tien" da tung duoc thu parse (ke ca cac token bi loai)."""

    candidates: list[MoneyCandidate]
    total_pattern_matches: int


@dataclass(slots=True)
class CategoryScore:
    """Diem so cho mot category cu the, kem ly do va tu khoa khop."""

    category: str | None
    score: float
    matched_by: str | None
    matched_keywords: list[str] = field(default_factory=list)
    ambiguous: bool = False


# ---------------------------------------------------------------------------
# Expense Text Parser module: entity rieng, khong phu thuoc OCR/bounding box.
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class ExpenseMoneyCandidate:
    """Mot ung vien so tien tim thay trong chuoi text tu do (khong OCR)."""

    raw_text: str
    value: int
    start: int
    end: int
    tier: str
    confidence: float


@dataclass(slots=True)
class ExpenseCategoryCandidate:
    """Diem so cho mot category, tinh tu phrase/keyword matching tren text."""

    category: str
    score: float
    matched_by: str | None
    matched_phrases: list[str] = field(default_factory=list)
    matched_strong_keywords: list[str] = field(default_factory=list)
    matched_medium_keywords: list[str] = field(default_factory=list)
    matched_negative_phrases: list[str] = field(default_factory=list)
    matched_aliases: list[str] = field(default_factory=list)
    ambiguous: bool = False
