"""Logic thuan (khong phu thuoc DB/CLI) de phan tich feedback:

    1. Calibration: confidence bucket vs ty le user_corrected.
    2. Goi y keyword/phrase con thieu tu cac truong hop user sua category.

Tach rieng khoi `scripts/feedback_analytics.py` de co the unit test doc
lap, khong can ket noi database that.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from app.services.expense_text_parser.text_normalizer import build_match_key

_WORD_PATTERN = re.compile(r"[a-z0-9]+")
MIN_ROWS_FOR_MEANINGFUL_CALIBRATION = 30

CONFIDENCE_BUCKETS: list[tuple[float, float]] = [
    (0.0, 0.5),
    (0.5, 0.6),
    (0.6, 0.7),
    (0.7, 0.8),
    (0.8, 0.9),
    (0.9, 1.0),
]


@dataclass(frozen=True, slots=True)
class FeedbackRow:
    """Rieng biet voi ORM model de logic tinh toan khong phu thuoc SQLAlchemy."""

    overall_confidence: float
    user_corrected: bool
    predicted_category: str | None
    final_category: str | None
    raw_text: str
    normalized_text: str


@dataclass(frozen=True, slots=True)
class BucketStat:
    bucket: tuple[float, float]
    total: int
    corrected: int

    @property
    def corrected_rate(self) -> float:
        return self.corrected / self.total if self.total else 0.0


def bucket_for(confidence: float) -> tuple[float, float]:
    for lo, hi in CONFIDENCE_BUCKETS:
        if lo <= confidence < hi:
            return (lo, hi)
    return CONFIDENCE_BUCKETS[-1]


def compute_calibration(rows: list[FeedbackRow]) -> list[BucketStat]:
    totals = {bucket: 0 for bucket in CONFIDENCE_BUCKETS}
    corrected = {bucket: 0 for bucket in CONFIDENCE_BUCKETS}
    for row in rows:
        bucket = bucket_for(row.overall_confidence)
        totals[bucket] += 1
        if row.user_corrected:
            corrected[bucket] += 1
    return [
        BucketStat(bucket=bucket, total=totals[bucket], corrected=corrected[bucket])
        for bucket in CONFIDENCE_BUCKETS
    ]


def load_existing_keyword_match_keys(
    category_rules_path: Path, text_aliases_path: Path
) -> dict[str, set[str]]:
    existing: dict[str, set[str]] = defaultdict(set)

    with category_rules_path.open("r", encoding="utf-8") as handle:
        rules = json.load(handle)
    for category, payload in rules.items():
        for key in ("phrases", "strong_keywords", "medium_keywords", "negative_phrases"):
            for phrase in payload.get(key, []):
                existing[category].add(build_match_key(phrase))

    if text_aliases_path.is_file():
        with text_aliases_path.open("r", encoding="utf-8") as handle:
            aliases = json.load(handle)
        for category, phrases in aliases.items():
            for phrase in phrases:
                existing[category].add(build_match_key(phrase))

    return existing


def extract_unknown_tokens(text: str, known_phrases: set[str]) -> set[str]:
    """Tach tu tu `text` (da hoac chua normalize) chua co trong known_phrases.

    Loai tru: token thuan so, token bat dau bang chu so (con sot cua so
    tien nhu "35k" - khong phai category keyword hop le).
    """
    match_key = build_match_key(text)
    tokens = set(_WORD_PATTERN.findall(match_key))
    known_tokens = {token for phrase in known_phrases for token in phrase.split()}
    return {
        token
        for token in tokens
        if token not in known_tokens
        and len(token) > 1
        and not token.isdigit()
        and not token[0].isdigit()
    }


def compute_keyword_suggestions(
    rows: list[FeedbackRow],
    existing_keywords: dict[str, set[str]],
) -> dict[str, Counter[str]]:
    """Chi xet cac ban ghi user sua CATEGORY (khac predicted_category)."""
    token_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        if not row.user_corrected or not row.final_category:
            continue
        if row.final_category == row.predicted_category:
            continue

        known_phrases = existing_keywords.get(row.final_category, set())
        unknown_tokens = extract_unknown_tokens(
            row.normalized_text or row.raw_text, known_phrases
        )
        for token in unknown_tokens:
            token_counts[row.final_category][token] += 1

    return token_counts
