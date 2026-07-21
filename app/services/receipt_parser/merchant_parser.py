"""Tim va chuan hoa ten merchant tu cac dong dau hoa don.

Uu tien:
    1. Loai bo cac dong khong phai merchant (dia chi, SDT, MST, website,
       email, so hoa don, ngay gio, ten thu ngan, tieu de hoa don).
    2. Chon candidate tot nhat trong top N% dong dau bang heuristic.
    3. Exact match alias mapping.
    4. Fuzzy match alias mapping (chi sau khi exact that bai, co prefilter).
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz

from app.core.config import Settings
from app.domain.entities import MerchantCandidate, OCRLine
from app.domain.enums import MerchantMatchedBy
from app.repositories.merchant_mapping_repository import (
    MerchantMappingEntry,
    MerchantMappingRepository,
)
from app.services.receipt_parser.text_normalizer import ReceiptTextNormalizer

_PHONE_PATTERN = re.compile(r"(?<!\d)0\d{9,10}(?!\d)")
_DATE_PATTERN = re.compile(r"\b\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}\b")
_TIME_PATTERN = re.compile(r"\b\d{1,2}:\d{2}\b")
_TAX_CODE_PATTERN = re.compile(r"(?<!\d)\d{10}(?:-\d{3})?(?!\d)")
_WEBSITE_EMAIL_PATTERN = re.compile(r"https?://|www\.|@|\.com\b|\.vn\b")
_CASHIER_PATTERN = re.compile(r"\b(thu ngân|thu ngan|nhân viên|nhan vien|quầy|quay)\b")
_INVOICE_HEADER_PATTERN = re.compile(
    r"hóa đơn bán hàng|hoa don ban hang|hóa đơn giá trị gia tăng|hoa don gia tri gia tang"
)
_DOC_CODE_PATTERN = re.compile(r"\b(mã hóa đơn|ma hoa don|mã giao dịch|ma giao dich|mst|hotline)\b")

_BRAND_HINT_TOKENS: tuple[str, ...] = (
    "công ty",
    "cong ty",
    "tnhh",
    "cửa hàng",
    "cua hang",
    "siêu thị",
    "sieu thi",
    "nhà thuốc",
    "nha thuoc",
    "mart",
    "shop",
    "store",
    "trường",
    "truong",
)

_DIGIT_PATTERN = re.compile(r"\d")
_LETTER_PATTERN = re.compile(r"[^\W\d_]", re.UNICODE)


class MerchantParser:
    """Trich xuat merchant tu OCR line va chuan hoa qua alias mapping."""

    def __init__(
        self,
        settings: Settings,
        text_normalizer: ReceiptTextNormalizer,
        mapping_repository: MerchantMappingRepository,
    ) -> None:
        self._settings = settings
        self._text_normalizer = text_normalizer
        self._mapping_repository = mapping_repository

    def is_noise_line(self, normalized_text: str) -> bool:
        if not normalized_text.strip():
            return True
        if _PHONE_PATTERN.search(normalized_text):
            return True
        if _DATE_PATTERN.search(normalized_text):
            return True
        if _TIME_PATTERN.search(normalized_text):
            return True
        if _TAX_CODE_PATTERN.search(normalized_text):
            return True
        if _WEBSITE_EMAIL_PATTERN.search(normalized_text):
            return True
        if _CASHIER_PATTERN.search(normalized_text):
            return True
        if _INVOICE_HEADER_PATTERN.search(normalized_text):
            return True
        if _DOC_CODE_PATTERN.search(normalized_text):
            return True
        digit_count = len(_DIGIT_PATTERN.findall(normalized_text))
        letter_count = len(_LETTER_PATTERN.findall(normalized_text))
        if digit_count > 0 and digit_count >= letter_count:
            return True
        return False

    def find_candidates(self, lines: list[OCRLine]) -> list[MerchantCandidate]:
        if not lines:
            return []

        total_lines = len(lines)
        top_count = max(1, int(total_lines * self._settings.merchant_top_block_ratio))
        top_lines = lines[:top_count]

        candidates: list[MerchantCandidate] = []
        for line in top_lines:
            if self.is_noise_line(line.normalized_text):
                continue
            text_length = len(line.normalized_text)
            if text_length < 2 or text_length > 80:
                continue

            heuristic_score = self._heuristic_score(line, total_lines)
            candidates.append(
                MerchantCandidate(
                    raw_text=line.text,
                    normalized_text=line.normalized_text,
                    match_key=line.match_key,
                    line_index=line.line_index,
                    ocr_confidence=line.avg_confidence,
                    heuristic_score=heuristic_score,
                )
            )
        return candidates

    def resolve(
        self, candidates: list[MerchantCandidate]
    ) -> tuple[str | None, str | None, float, str | None, str | None]:
        """Tra ve (raw_name, normalized_name, confidence, matched_by, default_category)."""
        if not candidates:
            return None, None, 0.0, None, None

        best = max(candidates, key=lambda candidate: candidate.heuristic_score)

        exact = self._mapping_repository.find_exact(best.match_key)
        if exact is not None:
            confidence = min(0.99, 0.90 + 0.09 * best.heuristic_score)
            return (
                best.raw_text,
                exact.canonical_name,
                confidence,
                MerchantMatchedBy.EXACT_ALIAS.value,
                exact.default_category,
            )

        fuzzy_entry, fuzzy_score = self._fuzzy_match(best.match_key)
        if fuzzy_entry is not None:
            confidence = min(0.95, (fuzzy_score / 100.0) * 0.9)
            return (
                best.raw_text,
                fuzzy_entry.canonical_name,
                confidence,
                MerchantMatchedBy.FUZZY_ALIAS.value,
                fuzzy_entry.default_category,
            )

        # Khong co mapping nao du tin cay: tra ve ten da chuan hoa hien thi,
        # confidence thap hon vi day chi la heuristic thuan tuy.
        confidence = round(min(0.6, 0.35 + 0.25 * best.heuristic_score), 4)
        display_name = best.normalized_text.title()
        return (
            best.raw_text,
            display_name,
            confidence,
            MerchantMatchedBy.HEURISTIC.value,
            None,
        )

    def _fuzzy_match(
        self, match_key: str
    ) -> tuple[MerchantMappingEntry | None, float]:
        candidates = self._mapping_repository.prefilter_candidates(
            match_key, self._settings.fuzzy_merchant_max_candidates
        )
        if not candidates:
            return None, 0.0

        best_entry: MerchantMappingEntry | None = None
        best_score = 0.0
        for entry in candidates:
            score = fuzz.token_sort_ratio(match_key, entry.match_key)
            if score > best_score:
                best_score = score
                best_entry = entry

        if best_entry is not None and best_score >= self._settings.fuzzy_merchant_threshold:
            return best_entry, best_score
        return None, best_score

    @staticmethod
    def _heuristic_score(line: OCRLine, total_lines: int) -> float:
        position_score = 1.0 - (line.line_index / max(total_lines, 1))
        length_score = 1.0 if 3 <= len(line.normalized_text) <= 60 else 0.5
        confidence_score = line.avg_confidence

        digit_count = len(_DIGIT_PATTERN.findall(line.normalized_text))
        letter_count = len(_LETTER_PATTERN.findall(line.normalized_text))
        letter_ratio_score = 1.0 if letter_count > digit_count else 0.4

        brand_hint_score = (
            1.0
            if any(token in line.normalized_text for token in _BRAND_HINT_TOKENS)
            else 0.5
        )

        return round(
            position_score * 0.35
            + length_score * 0.15
            + confidence_score * 0.25
            + letter_ratio_score * 0.15
            + brand_hint_score * 0.10,
            4,
        )
