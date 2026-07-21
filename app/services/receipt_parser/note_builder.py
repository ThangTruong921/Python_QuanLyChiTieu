"""Xay dung ghi chu ngan gon cho giao dich.

Version 1 KHONG co gang lay toan bo line item hay parse day du tung san
pham. Ghi chu duoc dung theo thu tu uu tien:

    1. Co merchant + category -> "<prefix theo category> <merchant>"
    2. Khong co merchant, co category -> template mac dinh cua category
    3. Khong co merchant, khong co category -> ghi chu chung chung

Ghi chu KHONG bao gio duoc lay truc tiep tu raw OCR (vd "HĐ: 000231 NV:
A12"): chi duoc ghep tu ten merchant da chuan hoa va cac template co san.

Ghi chu "top item ro rang" (section 11.2 trong tai lieu thiet ke) chua
duoc trien khai trong Version 1: cac test case chinh thuc (section 18)
deu ky vong note dang merchant-only, va viec suy luan "top item" tin cay
doi hoi lien ket gia/san pham chinh xac hon nhung gi OCR block hien co.
Day duoc ghi nhan la gioi han can nang cap trong Version 2.
"""

from __future__ import annotations

from app.core.config import Settings
from app.domain.constants import CATEGORY_MERCHANT_NOTE_PREFIX, CATEGORY_NOTE_TEMPLATES

_GENERIC_FALLBACK_NOTE = "Giao dịch chưa xác định"
_GENERIC_MERCHANT_ONLY_NOTE_PREFIX = "Chi tiêu tại"


class ReceiptNoteBuilder:
    """Sinh ghi chu ngan cho giao dich, khong vuot qua note_max_length."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def build(
        self,
        *,
        merchant_name: str | None,
        merchant_confidence: float,
        category: str | None,
        category_confidence: float,
    ) -> tuple[str, float]:
        """Tra ve (note, note_confidence)."""
        if merchant_name and category is not None:
            prefix = CATEGORY_MERCHANT_NOTE_PREFIX.get(category)
            if prefix:
                note = f"{prefix} {merchant_name}"
                return self._finalize(note, merchant_confidence)

        if merchant_name:
            note = f"{_GENERIC_MERCHANT_ONLY_NOTE_PREFIX} {merchant_name}"
            return self._finalize(note, min(merchant_confidence, 0.6))

        if category is not None:
            template = CATEGORY_NOTE_TEMPLATES.get(category)
            if template:
                return self._finalize(template, category_confidence)

        return self._finalize(_GENERIC_FALLBACK_NOTE, 0.3)

    def _finalize(self, note: str, confidence: float) -> tuple[str, float]:
        max_length = self._settings.note_max_length
        if len(note) > max_length:
            note = note[: max_length - 1].rstrip() + "…"
        return note, round(max(0.0, min(0.99, confidence)), 4)
