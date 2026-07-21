"""Phan loai giao dich vao 1 trong 5 category mac dinh.

Khong dung machine learning trong Version 1. Phan loai bang weighted
rule-based scoring, theo thu tu uu tien:

    1. User merchant history      (chua co du lieu trong Version 1)
    2. Exact merchant mapping
    3. Merchant fuzzy mapping
    4. Category keyword scoring (high/medium weight tren toan bo text)
    5. Note/item keyword scoring (cung tu khoa, tang cuong khi xuat hien
       trong chinh cac dong san pham/item, khong phai dong merchant)
    6. Khong xac dinh -> can review
"""

from __future__ import annotations

from app.core.config import Settings
from app.domain.constants import CATEGORY_WEIGHTS
from app.domain.entities import CategoryScore, OCRLine
from app.domain.enums import CategoryMatchedBy
from app.repositories.category_rule_repository import CategoryRuleRepository

_TOTAL_LINE_HINT_KEYWORDS: tuple[str, ...] = (
    "tổng",
    "thanh toán",
    "total",
    "tạm tính",
    "subtotal",
)


class ExpenseCategoryClassifier:
    """Phan loai category theo cascade uu tien + keyword scoring."""

    def __init__(self, settings: Settings, rule_repository: CategoryRuleRepository) -> None:
        self._settings = settings
        self._rule_repository = rule_repository

    def classify(
        self,
        *,
        merchant_default_category: str | None,
        merchant_matched_by: str | None,
        lines: list[OCRLine],
        full_normalized_text: str,
        user_history_category: tuple[str, float] | None = None,
    ) -> CategoryScore:
        keyword_scores = self._score_by_keywords(lines, full_normalized_text)

        # Uu tien 1: user merchant history (chua co nguon du lieu trong V1).
        if user_history_category is not None:
            category, base_confidence = user_history_category
            return CategoryScore(
                category=category,
                score=min(0.99, base_confidence),
                matched_by=CategoryMatchedBy.USER_HISTORY.value,
                matched_keywords=[],
            )

        # Uu tien 2 & 3: merchant mapping (exact/fuzzy) tu MerchantParser.
        if merchant_default_category is not None and merchant_matched_by in (
            "exact_alias",
            "fuzzy_alias",
        ):
            weight_key = (
                "merchant_exact" if merchant_matched_by == "exact_alias" else "merchant_fuzzy"
            )
            confidence = CATEGORY_WEIGHTS[weight_key]
            corroboration = keyword_scores.get(merchant_default_category)
            matched_keywords: list[str] = []
            if corroboration is not None and corroboration.score > 0:
                confidence = min(0.99, confidence + 0.03)
                matched_keywords = corroboration.matched_keywords
            matched_by = (
                CategoryMatchedBy.MERCHANT_MAPPING.value
                if merchant_matched_by == "exact_alias"
                else CategoryMatchedBy.MERCHANT_FUZZY.value
            )
            return CategoryScore(
                category=merchant_default_category,
                score=round(confidence, 4),
                matched_by=matched_by,
                matched_keywords=matched_keywords,
            )

        # Uu tien 4 & 5: keyword scoring tren toan bo text + item lines.
        if not keyword_scores:
            return CategoryScore(category=None, score=0.0, matched_by=None)

        ranked = sorted(keyword_scores.values(), key=lambda item: item.score, reverse=True)
        top = ranked[0]
        if top.score <= 0.0:
            return CategoryScore(category=None, score=0.0, matched_by=None)

        second_score = ranked[1].score if len(ranked) > 1 else 0.0
        top.ambiguous = (top.score - second_score) < self._settings.category_ambiguous_gap
        return top

    def _score_by_keywords(
        self, lines: list[OCRLine], full_normalized_text: str
    ) -> dict[str, CategoryScore]:
        item_line_text = self._build_item_line_text(lines)

        scores: dict[str, CategoryScore] = {}
        for rule in self._rule_repository.all_rules():
            matched_keywords: list[str] = []
            raw_score = 0.0

            for keyword in rule.high_weight_keywords:
                if keyword in full_normalized_text:
                    raw_score += CATEGORY_WEIGHTS["high_weight_keyword"]
                    matched_keywords.append(keyword)

            for keyword in rule.medium_weight_keywords:
                if keyword in full_normalized_text:
                    raw_score += CATEGORY_WEIGHTS["medium_weight_keyword"]
                    matched_keywords.append(keyword)

            # Note/item keyword scoring: tang cuong neu tu khoa xuat hien
            # ngay trong cac dong san pham (khong phai dong merchant/tong).
            for keyword in (*rule.high_weight_keywords, *rule.medium_weight_keywords):
                if keyword in item_line_text:
                    raw_score += CATEGORY_WEIGHTS["item_keyword"]

            if matched_keywords and any(
                negative in full_normalized_text for negative in rule.negative_keywords
            ):
                raw_score *= self._settings.category_negative_penalty_factor

            if raw_score <= 0.0:
                continue

            scores[rule.category] = CategoryScore(
                category=rule.category,
                score=round(raw_score, 4),
                matched_by=CategoryMatchedBy.KEYWORD_SCORING.value,
                matched_keywords=matched_keywords,
            )

        # Chuan hoa tuong doi ve [0, 1]: category diem cao nhat tien gan 1.0,
        # cac category con lai theo ty le, thay vi clamp doc lap tung
        # category (se lam mat kha nang phan biet khi nhieu category cung
        # vuot qua 1.0 truoc khi chuan hoa).
        if scores:
            max_raw = max(item.score for item in scores.values())
            if max_raw > 0:
                for item in scores.values():
                    item.score = round(min(1.0, item.score / max_raw), 4)

        return scores

    @staticmethod
    def _build_item_line_text(lines: list[OCRLine]) -> str:
        if not lines:
            return ""
        item_lines = [
            line.normalized_text
            for line in lines[1:]
            if not any(hint in line.normalized_text for hint in _TOTAL_LINE_HINT_KEYWORDS)
        ]
        return "\n".join(item_lines)
