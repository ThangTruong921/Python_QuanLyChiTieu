"""Trich xuat ghi chu tu chinh noi dung text nguoi dung go.

Quy tac chinh: note = noi dung goc SAU KHI loai phan so tien. KHONG tu y
doi note thanh template neu van con noi dung co y nghia - dieu nay khac
voi module hoa don (noi merchant-only note la mac dinh).

Chi dung CATEGORY_NOTE_TEMPLATES khi note sau khi loai tien bi RONG hoac
qua ngan de co y nghia.
"""

from __future__ import annotations

import re

from app.core.config import Settings
from app.domain.constants import CATEGORY_NOTE_TEMPLATES
from app.domain.entities import ExpenseMoneyCandidate

_TRAILING_PUNCT_PATTERN = re.compile(r"^[\s,;:\-–—.]+|[\s,;:\-–—.]+$")
_MULTI_SPACE_PATTERN = re.compile(r"\s+")
_MIN_MEANINGFUL_LENGTH = 2


class ExpenseNoteExtractor:
    """Xay dung note ngan tu display_text, giu nguyen y nguoi dung."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def extract(
        self,
        *,
        display_text: str,
        money_candidates: list[ExpenseMoneyCandidate],
        category: str | None,
    ) -> tuple[str | None, float]:
        cleaned = self._remove_money_spans(display_text, money_candidates)
        cleaned = self._cleanup(cleaned)

        if len(cleaned) < _MIN_MEANINGFUL_LENGTH:
            if category is not None:
                template = CATEGORY_NOTE_TEMPLATES.get(category)
                if template:
                    return template, 0.70
            return None, 0.0

        note = self._capitalize_first(cleaned)
        max_length = self._settings.text_note_max_length
        if len(note) > max_length:
            note = note[: max_length - 1].rstrip() + "…"
        return note, 0.95

    @staticmethod
    def _remove_money_spans(
        display_text: str, money_candidates: list[ExpenseMoneyCandidate]
    ) -> str:
        if not money_candidates:
            return display_text

        spans = sorted((candidate.start, candidate.end) for candidate in money_candidates)
        pieces: list[str] = []
        cursor = 0
        for start, end in spans:
            if start < cursor:
                continue
            pieces.append(display_text[cursor:start])
            cursor = end
        pieces.append(display_text[cursor:])
        return "".join(pieces)

    @staticmethod
    def _cleanup(text: str) -> str:
        cleaned = _MULTI_SPACE_PATTERN.sub(" ", text).strip()
        previous = None
        while previous != cleaned:
            previous = cleaned
            cleaned = _TRAILING_PUNCT_PATTERN.sub("", cleaned).strip()
        return cleaned

    @staticmethod
    def _capitalize_first(text: str) -> str:
        if not text:
            return text
        return text[0].upper() + text[1:]
