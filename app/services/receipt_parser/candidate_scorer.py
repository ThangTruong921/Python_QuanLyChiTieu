"""Tinh diem cho tung MoneyCandidate.

Cong thuc (co the dieu chinh qua Settings):

    final_score = keyword_score * w_keyword
                + position_score * w_position
                + alignment_score * w_alignment
                + ocr_confidence_score * w_ocr_confidence
                + consistency_score * w_consistency
                - penalty_score
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.domain.entities import MoneyCandidate, OCRLine

KeywordWeights = dict[str, float]


@dataclass(slots=True)
class KeywordMatch:
    positive_weight: float
    positive_keywords: list[str]
    negative_weight: float
    negative_keywords: list[str]


def find_keyword_matches(
    text: str,
    positive_keywords: KeywordWeights,
    negative_keywords: KeywordWeights,
) -> KeywordMatch:
    """Tim positive/negative keyword xuat hien trong `text` (da normalize)."""
    matched_positive: list[str] = []
    positive_weight = 0.0
    for keyword, weight in positive_keywords.items():
        if keyword in text:
            matched_positive.append(keyword)
            if weight > positive_weight:
                positive_weight = weight

    matched_negative: list[str] = []
    negative_weight = 0.0
    for keyword, weight in negative_keywords.items():
        if keyword in text:
            matched_negative.append(keyword)
            if weight < negative_weight:
                negative_weight = weight

    return KeywordMatch(
        positive_weight=positive_weight,
        positive_keywords=matched_positive,
        negative_weight=negative_weight,
        negative_keywords=matched_negative,
    )


class MoneyCandidateScorer:
    """Tinh diem cho MoneyCandidate dua tren keyword, vi tri va OCR context."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def score(
        self,
        *,
        raw_text: str,
        normalized_value: int,
        line: OCRLine,
        total_lines: int,
        keyword_match_same_line: KeywordMatch,
        keyword_match_prev_line: KeywordMatch | None,
        correction_applied: bool,
        currency_marker_present: bool,
        number_position_in_line: int,
        keyword_end_position_in_line: int | None,
    ) -> MoneyCandidate:
        settings = self._settings

        keyword_score, matched_positive, matched_negative = self._compute_keyword_score(
            keyword_match_same_line, keyword_match_prev_line
        )

        position_score = self._compute_position_score(line.line_index, total_lines)
        alignment_score = self._compute_alignment_score(
            has_keyword_same_line=bool(keyword_match_same_line.positive_keywords),
            keyword_end_position_in_line=keyword_end_position_in_line,
            number_position_in_line=number_position_in_line,
        )
        ocr_confidence_score = max(0.0, min(1.0, line.avg_confidence))
        consistency_score = 0.7 if correction_applied else 1.0
        if currency_marker_present:
            consistency_score = min(1.0, consistency_score + 0.1)

        penalty_score = 0.0
        if (
            normalized_value < settings.money_min_reasonable_amount
            or normalized_value > settings.money_max_reasonable_amount
        ):
            penalty_score += 0.20

        final_score = (
            keyword_score * settings.money_score_weight_keyword
            + position_score * settings.money_score_weight_position
            + alignment_score * settings.money_score_weight_alignment
            + ocr_confidence_score * settings.money_score_weight_ocr_confidence
            + consistency_score * settings.money_score_weight_consistency
            - penalty_score
        )

        block_index = line.block_indices[0] if line.block_indices else None
        return MoneyCandidate(
            raw_text=raw_text,
            normalized_value=normalized_value,
            line_index=line.line_index,
            block_index=block_index,
            y_position=line.y_center,
            matched_positive_keywords=matched_positive,
            matched_negative_keywords=matched_negative,
            keyword_score=round(keyword_score, 4),
            position_score=round(position_score, 4),
            alignment_score=round(alignment_score, 4),
            ocr_confidence_score=round(ocr_confidence_score, 4),
            consistency_score=round(consistency_score, 4),
            penalty_score=round(penalty_score, 4),
            final_score=round(final_score, 4),
        )

    @staticmethod
    def _compute_keyword_score(
        same_line: KeywordMatch, prev_line: KeywordMatch | None
    ) -> tuple[float, list[str], list[str]]:
        positive_weight = same_line.positive_weight
        negative_weight = same_line.negative_weight
        matched_positive = list(same_line.positive_keywords)
        matched_negative = list(same_line.negative_keywords)

        if prev_line is not None:
            # Nhan/label co the nam o dong truoc so tien; giam trong so vi
            # do tin cay thap hon so voi cung dong.
            dampen = 0.85
            if prev_line.positive_weight * dampen > positive_weight:
                positive_weight = prev_line.positive_weight * dampen
                matched_positive = matched_positive + prev_line.positive_keywords
            if prev_line.negative_weight * dampen < negative_weight:
                negative_weight = prev_line.negative_weight * dampen
                matched_negative = matched_negative + prev_line.negative_keywords

        combined = max(-1.0, min(1.0, positive_weight + negative_weight))
        return combined, matched_positive, matched_negative

    @staticmethod
    def _compute_position_score(line_index: int, total_lines: int) -> float:
        if total_lines <= 1:
            return 1.0
        return line_index / (total_lines - 1)

    @staticmethod
    def _compute_alignment_score(
        *,
        has_keyword_same_line: bool,
        keyword_end_position_in_line: int | None,
        number_position_in_line: int,
    ) -> float:
        if not has_keyword_same_line or keyword_end_position_in_line is None:
            return 0.5
        if number_position_in_line >= keyword_end_position_in_line:
            return 1.0
        return 0.4
