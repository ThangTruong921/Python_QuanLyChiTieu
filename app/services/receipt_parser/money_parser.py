"""Trich xuat so tien tu cac dong OCR da normalize.

Muc tieu la lay dung so tien nguoi dung THUC TRA, khong phai lay so lon
nhat xuat hien tren hoa don (co the la "tien khach dua").

Quy trinh:
    1. Loai bo cac dong ro rang la ma so/lien he (hoa don, giao dich, MST,
       hotline...) truoc khi tim so tien.
    2. Tim tat ca token "nghi ngo la tien" bang MONEY_PATTERN (cho phep xen
       ky tu OCR de nham O/o/I/l/B/S).
    3. Sua loi OCR theo ngu canh (normalize_money_context) roi parse ve int.
    4. Cham diem tung candidate (candidate_scorer) va chon candidate tot
       nhat theo threshold cau hinh trong Settings.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.core.config import Settings
from app.domain.entities import MoneyCandidate, MoneyExtractionResult, OCRLine
from app.services.receipt_parser.candidate_scorer import (
    KeywordMatch,
    KeywordWeights,
    MoneyCandidateScorer,
    find_keyword_matches,
)
from app.services.receipt_parser.text_normalizer import ReceiptTextNormalizer

# ---------------------------------------------------------------------------
# Regex duoc compile mot lan khi module duoc import.
# ---------------------------------------------------------------------------

# Token gom chu so va cac ky tu OCR de nham lan (O/o/I/l/B/S), phan cach
# boi dau `.`, `,` hoac khoang trang theo tung nhom 3 chu so, hoac mot day
# so lien tuc tu 4-9 chu so (khong co phan cach). Bounds (lookaround) dam
# bao khong khop giua mot chuoi chu-so lien tuc (vd ma hoa don, so dien
# thoai voi 10-11 chu so).
MONEY_PATTERN = re.compile(
    r"(?<![0-9A-Za-zÀ-ỹ])"
    r"(?P<num>"
    r"[0-9OoIlBSbs]{1,3}(?:[.,][0-9OoIlBSbs]{3}){1,3}"
    r"|[0-9OoIlBSbs]{1,3}(?:\s[0-9OoIlBSbs]{3}){1,3}"
    r"|[0-9OoIlBSbs]{4,9}"
    r")"
    r"(?![0-9A-Za-zÀ-ỹ])"
)

MONEY_WITH_CURRENCY_PATTERN = re.compile(
    MONEY_PATTERN.pattern + r"\s*(?P<currency>đ)"
)

_PHONE_NUMBER_PATTERN = re.compile(r"(?<!\d)0[35789]\d{8}(?!\d)")
_TAX_CODE_PATTERN = re.compile(r"(?<!\d)\d{10}(?:-\d{3})?(?!\d)")

# Cac dong chua tu khoa nay se bi loai khoi qua trinh tim tien (ma hoa don,
# ma giao dich, MST, hotline...). MONEY_AFTER_KEYWORD_PATTERN duoc build
# dong tu danh sach total keyword de xac nhan nhanh cap "keyword: so tien".
_EXCLUDE_LINE_KEYWORDS: tuple[str, ...] = (
    "mã hóa đơn",
    "mã giao dịch",
    "mã số thuế",
    "mã cửa hàng",
    "mã thu ngân",
    "mst",
    "hotline",
    "website",
    "email",
    "nv:",
    "mđh",
    "số hóa đơn",
    "invoice no",
)


def _load_keyword_weights(path: Path) -> KeywordWeights:
    with path.open("r", encoding="utf-8") as handle:
        raw: dict[str, float] = json.load(handle)
    # Sap xep tu khoa dai truoc de match dai dien duoc uu tien khi finditer.
    return dict(sorted(raw.items(), key=lambda item: len(item[0]), reverse=True))


def build_money_after_keyword_pattern(positive_keywords: KeywordWeights) -> re.Pattern[str]:
    """Build pattern dong: "<total keyword> ... <so tien>" tren cung dong."""
    escaped = sorted(
        (re.escape(keyword) for keyword in positive_keywords), key=len, reverse=True
    )
    keyword_alternation = "|".join(escaped)
    return re.compile(
        rf"(?P<keyword>{keyword_alternation})\s*[:\-]?\s*"
        rf"(?:{MONEY_PATTERN.pattern})"
    )


class ReceiptMoneyParser:
    """Trich xuat va chon so tien tong tren hoa don."""

    def __init__(
        self,
        settings: Settings,
        text_normalizer: ReceiptTextNormalizer,
        scorer: MoneyCandidateScorer,
    ) -> None:
        self._settings = settings
        self._text_normalizer = text_normalizer
        self._scorer = scorer
        self._positive_keywords = _load_keyword_weights(
            settings.config_data_dir / "total_keywords.json"
        )
        self._negative_keywords = _load_keyword_weights(
            settings.config_data_dir / "negative_total_keywords.json"
        )
        self.money_after_keyword_pattern = build_money_after_keyword_pattern(
            self._positive_keywords
        )

    def find_candidates(self, lines: list[OCRLine]) -> MoneyExtractionResult:
        """Tim tat ca candidate so tien hop le tren toan bo hoa don."""
        candidates: list[MoneyCandidate] = []
        total_pattern_matches = 0
        total_lines = len(lines)
        line_keyword_cache: dict[int, KeywordMatch] = {}
        # Dong "chi la nhan" (khong tu chua so tien nao) moi duoc phep cho
        # muon keyword sang dong ke tiep, tranh keyword cua dong TONG bi ro
        # ri sang dong ngay sau no (vd "Tien khach dua").
        line_has_number = [bool(MONEY_PATTERN.search(line.normalized_text)) for line in lines]

        def keyword_match_for(line: OCRLine) -> KeywordMatch:
            if line.line_index not in line_keyword_cache:
                line_keyword_cache[line.line_index] = find_keyword_matches(
                    line.normalized_text, self._positive_keywords, self._negative_keywords
                )
            return line_keyword_cache[line.line_index]

        for index, line in enumerate(lines):
            if self._is_excluded_context_line(line.normalized_text):
                continue
            if self._looks_like_phone_or_tax_code(line.normalized_text):
                continue

            same_line_kw = keyword_match_for(line)
            prev_line_kw = (
                keyword_match_for(lines[index - 1])
                if index > 0 and not line_has_number[index - 1]
                else None
            )

            for match in MONEY_PATTERN.finditer(line.normalized_text):
                total_pattern_matches += 1
                raw_token = match.group("num")
                corrected_token = self._text_normalizer.normalize_money_context(raw_token)
                value = self._parse_int(corrected_token)
                if value is None:
                    continue

                correction_applied = corrected_token != raw_token
                currency_present = bool(
                    re.match(r"\s*đ", line.normalized_text[match.end():])
                )
                keyword_end_position = self._find_keyword_end_position(
                    line.normalized_text, same_line_kw.positive_keywords
                )

                candidate = self._scorer.score(
                    raw_text=match.group(0).strip(),
                    normalized_value=value,
                    line=line,
                    total_lines=total_lines,
                    keyword_match_same_line=same_line_kw,
                    keyword_match_prev_line=prev_line_kw,
                    correction_applied=correction_applied,
                    currency_marker_present=currency_present,
                    number_position_in_line=match.start("num"),
                    keyword_end_position_in_line=keyword_end_position,
                )
                candidates.append(candidate)

        return MoneyExtractionResult(
            candidates=candidates, total_pattern_matches=total_pattern_matches
        )

    def select_total(
        self, candidates: list[MoneyCandidate]
    ) -> tuple[MoneyCandidate | None, str, bool]:
        """Chon candidate tot nhat. Tra ve (candidate, status, ambiguous).

        status: "high_confidence" | "need_review" | "not_found" | "low_confidence"
        ambiguous: True neu 2 candidate diem cao nhat qua gan nhau.
        """
        if not candidates:
            return None, "not_found", False

        ranked = sorted(candidates, key=lambda candidate: candidate.final_score, reverse=True)
        best = ranked[0]
        second_score = ranked[1].final_score if len(ranked) > 1 else -1.0
        ambiguous = (best.final_score - second_score) < self._settings.money_ambiguous_gap

        if best.final_score >= self._settings.money_high_confidence_score:
            return best, "high_confidence", ambiguous
        if best.final_score >= self._settings.money_review_score:
            return best, "need_review", ambiguous
        return None, "low_confidence", False

    @staticmethod
    def _parse_int(token: str) -> int | None:
        digits = re.sub(r"[.,\s]", "", token)
        if not digits.isdigit():
            return None
        return int(digits)

    @staticmethod
    def _find_keyword_end_position(text: str, keywords: list[str]) -> int | None:
        ends: list[int] = []
        for keyword in keywords:
            idx = text.find(keyword)
            if idx >= 0:
                ends.append(idx + len(keyword))
        return min(ends) if ends else None

    @staticmethod
    def _is_excluded_context_line(normalized_text: str) -> bool:
        return any(keyword in normalized_text for keyword in _EXCLUDE_LINE_KEYWORDS)

    @staticmethod
    def _looks_like_phone_or_tax_code(normalized_text: str) -> bool:
        return bool(
            _PHONE_NUMBER_PATTERN.search(normalized_text)
            or _TAX_CODE_PATTERN.search(normalized_text)
        )
