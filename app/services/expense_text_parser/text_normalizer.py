"""Chuan hoa chuoi text tu do (khong OCR) cho Expense Text Parser.

Tao ra hai dang du lieu, doc lap hoan toan voi module receipt/OCR:

    - ``display_text``: giu dau tieng Viet va nguyen van y nguoi dung go,
      dung de hien thi va lam note.
    - ``match_key``: bo dau, lowercase, chi giu chu/so/khoang trang, dung
      cho phrase/keyword matching cua category classifier.

Khong dung lai bat ky logic nao tu ``app.services.receipt_parser`` de
dam bao thay doi o module hoa don khong anh huong toi luong text tu do.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

# ---------------------------------------------------------------------------
# Regex duoc compile mot lan khi module duoc import.
# ---------------------------------------------------------------------------

_CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_NEWLINE_PATTERN = re.compile(r"\r\n|\r|\n")
_MULTI_SPACE_PATTERN = re.compile(r"\s+")
_REPEATED_PUNCT_PATTERN = re.compile(r"([.,!?:;\-])\1+")

_NON_ALNUM_SPACE_PATTERN = re.compile(r"[^a-z0-9\s]")
_VIETNAMESE_D_PATTERN = re.compile(r"[đĐ]")


def _load_typo_rules(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _build_typo_pattern(rules: dict[str, str]) -> re.Pattern[str] | None:
    if not rules:
        return None
    escaped = sorted((re.escape(key) for key in rules), key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(escaped) + r")\b", flags=re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class NormalizedExpenseText:
    display_text: str
    match_key: str


@lru_cache(maxsize=10_000)
def build_match_key(text: str) -> str:
    """Tao match_key: bo dau, lowercase, chi giu chu/so/khoang trang."""
    if not text:
        return ""
    working = _VIETNAMESE_D_PATTERN.sub("d", text)
    decomposed = unicodedata.normalize("NFD", working)
    without_marks = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )
    lowered = without_marks.lower()
    only_alnum_space = _NON_ALNUM_SPACE_PATTERN.sub(" ", lowered)
    return _MULTI_SPACE_PATTERN.sub(" ", only_alnum_space).strip()


class ExpenseTextNormalizer:
    """Chuan hoa raw text thanh display_text va match_key."""

    def __init__(self, typo_rules_path: Path) -> None:
        self._typo_rules = _load_typo_rules(typo_rules_path)
        self._typo_pattern = _build_typo_pattern(self._typo_rules)

    def normalize(self, raw_text: str) -> NormalizedExpenseText:
        display_text = self._build_display_text(raw_text)
        match_key = build_match_key(display_text)
        return NormalizedExpenseText(display_text=display_text, match_key=match_key)

    def _build_display_text(self, raw_text: str) -> str:
        if not raw_text:
            return ""

        text = unicodedata.normalize("NFC", raw_text)
        text = _NEWLINE_PATTERN.sub(" ", text)
        text = _CONTROL_CHAR_PATTERN.sub("", text)
        text = self._apply_typo_corrections(text)
        text = _REPEATED_PUNCT_PATTERN.sub(r"\1", text)
        text = _MULTI_SPACE_PATTERN.sub(" ", text)
        return text.strip()

    def _apply_typo_corrections(self, text: str) -> str:
        if self._typo_pattern is None:
            return text

        def _replace(match: re.Match[str]) -> str:
            key = match.group(0).lower()
            return self._typo_rules.get(key, match.group(0))

        return self._typo_pattern.sub(_replace, text)
