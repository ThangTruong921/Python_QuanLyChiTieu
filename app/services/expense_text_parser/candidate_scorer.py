"""Tinh diem cho tung ExpenseCategoryCandidate.

Uu tien phrase hon token: exact_phrase (1.00) > alias_match (0.60) >
strong_keyword (0.70)... cu the theo EXPENSE_TEXT_CATEGORY_WEIGHTS. Diem
la TONG (khong clamp tung category doc lap) de giu nguyen y nghia
threshold tuyet doi o section 17.4 (>=1.0 la "cao").

Matching dung TOKEN BOUNDARY (khong phai substring don gian) de tranh loi
nhu "ăn" khop nham trong "văn phòng" (sau khi bo dau: "an" la substring
cua "van" nhung khong phai la mot token rieng).
"""

from __future__ import annotations

from app.core.config import Settings
from app.domain.constants import EXPENSE_TEXT_CATEGORY_WEIGHTS
from app.domain.entities import ExpenseCategoryCandidate
from app.repositories.expense_category_rule_repository import CategoryRule


def pad_match_key(match_key: str) -> str:
    """Bao quanh boi khoang trang de kiem tra token boundary bang substring."""
    return f" {match_key} " if match_key else " "


def contains_token_phrase(padded_match_key: str, phrase_key: str) -> bool:
    if not phrase_key:
        return False
    return f" {phrase_key} " in padded_match_key


class ExpenseCategoryScorer:
    """Cham diem 1 category dua tren cac tier phrase/keyword da khop."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def score_rule(
        self, rule: CategoryRule, padded_match_key: str
    ) -> ExpenseCategoryCandidate:
        matched_phrases: list[str] = []
        matched_strong: list[str] = []
        matched_medium: list[str] = []
        matched_negative: list[str] = []
        matched_aliases: list[str] = []
        raw_score = 0.0

        for phrase in rule.phrases:
            if contains_token_phrase(padded_match_key, phrase.match_key):
                raw_score += EXPENSE_TEXT_CATEGORY_WEIGHTS["exact_phrase"]
                matched_phrases.append(phrase.text)

        for keyword in rule.strong_keywords:
            if contains_token_phrase(padded_match_key, keyword.match_key):
                raw_score += EXPENSE_TEXT_CATEGORY_WEIGHTS["strong_keyword"]
                matched_strong.append(keyword.text)

        for keyword in rule.medium_keywords:
            if contains_token_phrase(padded_match_key, keyword.match_key):
                raw_score += EXPENSE_TEXT_CATEGORY_WEIGHTS["medium_keyword"]
                matched_medium.append(keyword.text)

        for alias in rule.aliases:
            if contains_token_phrase(padded_match_key, alias.match_key):
                raw_score += EXPENSE_TEXT_CATEGORY_WEIGHTS["alias_match"]
                matched_aliases.append(alias.text)

        for negative in rule.negative_phrases:
            if contains_token_phrase(padded_match_key, negative.match_key):
                raw_score += EXPENSE_TEXT_CATEGORY_WEIGHTS["negative_phrase"]
                matched_negative.append(negative.text)

        if matched_phrases:
            matched_by = "exact_phrase"
        elif matched_strong:
            matched_by = "strong_keyword"
        elif matched_aliases:
            matched_by = "alias_match"
        elif matched_medium:
            matched_by = "medium_keyword"
        else:
            matched_by = None

        return ExpenseCategoryCandidate(
            category=rule.category,
            score=round(raw_score, 4),
            matched_by=matched_by,
            matched_phrases=matched_phrases,
            matched_strong_keywords=matched_strong,
            matched_medium_keywords=matched_medium,
            matched_negative_phrases=matched_negative,
            matched_aliases=matched_aliases,
        )
