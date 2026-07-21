"""Tinh overall_confidence cho Expense Text Parser.

Amount va category la hai truong quan trong nhat. Confidence khong bao
gio duoc lam tron ve 1.0 tuyet doi.
"""

from __future__ import annotations

from app.core.config import Settings


class ExpenseConfidenceCalculator:
    """Tinh overall_confidence tu amount/category/note confidence."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def calculate(
        self,
        *,
        amount_confidence: float,
        category_confidence: float,
        note_confidence: float,
    ) -> float:
        settings = self._settings
        overall = (
            amount_confidence * settings.text_confidence_weight_amount
            + category_confidence * settings.text_confidence_weight_category
            + note_confidence * settings.text_confidence_weight_note
        )
        return self.clamp(overall)

    def clamp(self, value: float) -> float:
        return round(max(0.0, min(self._settings.text_confidence_max_value, value)), 4)
