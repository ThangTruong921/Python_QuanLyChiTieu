"""Tinh overall_confidence tu confidence cua tung truong.

Total la truong quan trong nhat nen co trong so cao nhat. Confidence
khong bao gio duoc lam tron ve 1.0 tuyet doi (gioi han settings.confidence_max_value).
"""

from __future__ import annotations

from app.core.config import Settings


class ConfidenceCalculator:
    """Tinh overall_confidence tu 4 confidence thanh phan."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def calculate_overall(
        self,
        *,
        total_confidence: float,
        category_confidence: float,
        note_confidence: float,
        merchant_confidence: float,
    ) -> float:
        settings = self._settings
        overall = (
            total_confidence * settings.confidence_weight_total
            + category_confidence * settings.confidence_weight_category
            + note_confidence * settings.confidence_weight_note
            + merchant_confidence * settings.confidence_weight_merchant
        )
        return self.clamp(overall)

    def clamp(self, value: float) -> float:
        return round(max(0.0, min(self._settings.confidence_max_value, value)), 4)
