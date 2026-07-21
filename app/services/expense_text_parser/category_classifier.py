"""Phan loai giao dich vao 1 trong 5 category, tu noi dung text truc tiep.

Khong dung machine learning, khong dung merchant (Version 1 khong xu ly
hoa don/merchant). Chi dua vao phrase/keyword xuat hien trong chinh cau
text, theo tier uu tien: exact_phrase > strong_keyword > alias_match >
medium_keyword > fuzzy_phrase > user_history (hook, chua co du lieu that
trong V1).
"""

from __future__ import annotations

from rapidfuzz import fuzz

from app.core.config import Settings
from app.domain.constants import EXPENSE_TEXT_CATEGORY_WEIGHTS
from app.domain.entities import ExpenseCategoryCandidate
from app.repositories.expense_category_rule_repository import (
    ExpenseCategoryRuleRepository,
    KeyedPhrase,
)
from app.services.expense_text_parser.candidate_scorer import (
    ExpenseCategoryScorer,
    pad_match_key,
)


def score_to_confidence(score: float) -> float:
    """Anh xa raw score (co the > 1.0 hoac am) ve confidence [0, 0.99].

    >=1.0   -> "cao"        -> [0.90, 0.99]
    [0.6,1) -> "trung binh" -> [0.60, 0.90)
    <0.6    -> "chua chac"  -> [0.0, 0.60)
    """
    if score <= 0:
        return 0.0
    if score < 0.60:
        return round(min(0.59, score * (0.59 / 0.60)), 4)
    if score < 1.0:
        return round(0.60 + (score - 0.60) * (0.30 / 0.40), 4)
    return round(min(0.99, 0.90 + (score - 1.0) / (score - 1.0 + 1.0) * 0.09), 4)


class ExpenseCategoryClassifier:
    """Phan loai category tu noi dung text, theo cascade uu tien."""

    def __init__(
        self,
        settings: Settings,
        rule_repository: ExpenseCategoryRuleRepository,
    ) -> None:
        self._settings = settings
        self._rule_repository = rule_repository
        self._scorer = ExpenseCategoryScorer(settings)

    def classify(
        self,
        *,
        match_key: str,
        user_history_category: tuple[str, float] | None = None,
    ) -> ExpenseCategoryCandidate:
        # Uu tien 1: user merchant/category history (chua co nguon du lieu
        # that trong Version 1 - hook de tuong thich kien truc).
        if user_history_category is not None:
            category, _base_confidence = user_history_category
            return ExpenseCategoryCandidate(
                category=category,
                score=EXPENSE_TEXT_CATEGORY_WEIGHTS["user_history"],
                matched_by="user_history",
            )

        padded_match_key = pad_match_key(match_key)
        candidates: list[ExpenseCategoryCandidate] = [
            self._scorer.score_rule(rule, padded_match_key)
            for rule in self._rule_repository.all_rules()
        ]
        positive = [candidate for candidate in candidates if candidate.score > 0]

        if not positive:
            fuzzy_candidate = self._try_fuzzy_match(padded_match_key)
            if fuzzy_candidate is not None:
                return fuzzy_candidate
            return ExpenseCategoryCandidate(category=None, score=0.0, matched_by=None)

        ranked = sorted(positive, key=lambda candidate: candidate.score, reverse=True)
        top = ranked[0]
        second_score = ranked[1].score if len(ranked) > 1 else 0.0
        top.ambiguous = (top.score - second_score) < self._settings.text_category_ambiguous_gap
        return top

    def confidence_for(self, candidate: ExpenseCategoryCandidate) -> float:
        if candidate.matched_by == "fuzzy_phrase":
            return min(
                self._settings.text_fuzzy_phrase_max_confidence,
                score_to_confidence(candidate.score),
            )
        return score_to_confidence(candidate.score)

    def _try_fuzzy_match(self, padded_match_key: str) -> ExpenseCategoryCandidate | None:
        """Fuzzy match nho: chi chay khi exact/keyword/alias khong tim ra gi.

        Gioi han so luong phrase so sanh (khong fuzzy tren toan bo du lieu).
        """
        query = padded_match_key.strip()
        if not query:
            return None

        phrase_pool: list[tuple[str, KeyedPhrase]] = (
            self._rule_repository.all_phrases_for_fuzzy()[
                : self._settings.text_fuzzy_phrase_max_candidates
            ]
        )

        best_category: str | None = None
        best_phrase: KeyedPhrase | None = None
        best_score = 0.0
        for category, phrase in phrase_pool:
            score = fuzz.token_set_ratio(query, phrase.match_key)
            if score > best_score:
                best_score = score
                best_category = category
                best_phrase = phrase

        if (
            best_category is None
            or best_phrase is None
            or best_score < self._settings.text_fuzzy_phrase_threshold
        ):
            return None

        return ExpenseCategoryCandidate(
            category=best_category,
            score=EXPENSE_TEXT_CATEGORY_WEIGHTS["fuzzy_phrase"],
            matched_by="fuzzy_phrase",
            matched_phrases=[best_phrase.text],
        )
