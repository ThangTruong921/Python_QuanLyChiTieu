"""Chuan hoa text OCR hoa don.

Module nay tao ra hai dang du lieu:

- ``normalized_text``: giu dau tieng Viet, dung de hien thi va phan tich.
- ``match_key``: bo dau, chi con chu/so, dung cho dictionary lookup va
  fuzzy matching.

Tat ca regex duoc compile mot lan khi module duoc import de dam bao hieu
nang (khong compile lai trong tung request).
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Regex duoc compile mot lan khi import module.
# ---------------------------------------------------------------------------

_CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_NEWLINE_PATTERN = re.compile(r"\r\n|\r")
_MULTI_BLANK_LINE_PATTERN = re.compile(r"\n{2,}")
_MULTI_SPACE_PATTERN = re.compile(r"[ \t]+")
_REPEATED_PUNCT_PATTERN = re.compile(r"([:\-/])\1+")

# Cac bien the ky hieu tien te can chuan hoa ve "đ".
_CURRENCY_VNDONG_WORD_PATTERN = re.compile(r"\bvn\s*đ\b|\bvnđ\b|\bvnd\b")
_CURRENCY_DONG_SIGN_PATTERN = re.compile(r"₫")

# Ky tu khong phai chu/so/khoang trang trong match_key.
_NON_ALNUM_SPACE_PATTERN = re.compile(r"[^a-z0-9\s]")
_MATCH_KEY_MULTI_SPACE_PATTERN = re.compile(r"\s+")

# Token duoc coi la "nghi ngo la tien" (chi gom chu so va cac ky tu OCR de
# nham lan O/o/I/l/B/S, co the xen dau cham/phay/khoang trang lam separator).
# Text dau vao da bi lowercase o normalize_text nen ca hai the (hoa/thuong)
# cua B/S deu duoc coi la confusable.
_MONEY_CONTEXT_TOKEN_PATTERN = re.compile(
    r"^[0-9OoIlBSbs]+(?:[.,\s][0-9OoIlBSbs]+)*$"
)
_HAS_DIGIT_PATTERN = re.compile(r"\d")

_MONEY_CONTEXT_TRANSLATION = str.maketrans(
    {
        "O": "0",
        "o": "0",
        "I": "1",
        "l": "1",
        "B": "8",
        "b": "8",
        "S": "5",
        "s": "5",
    }
)

_VIETNAMESE_D_PATTERN = re.compile(r"[đĐ]")


class ReceiptTextNormalizer:
    """Chuan hoa raw OCR text thanh normalized_text va match_key."""

    def normalize_text(self, raw_text: str) -> str:
        """Chuan hoa text nhung van giu dau tieng Viet.

        Cac buoc: Unicode NFC, lowercase, chuan hoa xuong dong, xoa ky tu
        dieu khien, chuan hoa ky hieu tien te, gop dau `:` `-` `/` lap lai,
        va gop nhieu khoang trang thanh mot.
        """
        if not raw_text:
            return ""

        text = unicodedata.normalize("NFC", raw_text)
        text = text.lower()
        text = _NEWLINE_PATTERN.sub("\n", text)
        text = _CONTROL_CHAR_PATTERN.sub("", text)
        text = _CURRENCY_DONG_SIGN_PATTERN.sub("đ", text)
        text = _CURRENCY_VNDONG_WORD_PATTERN.sub("đ", text)
        text = _REPEATED_PUNCT_PATTERN.sub(r"\1", text)

        lines = text.split("\n")
        cleaned_lines = [_MULTI_SPACE_PATTERN.sub(" ", line).strip() for line in lines]
        text = "\n".join(cleaned_lines)
        text = _MULTI_BLANK_LINE_PATTERN.sub("\n", text)
        return text.strip()

    def build_match_key(self, text: str) -> str:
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
        return _MATCH_KEY_MULTI_SPACE_PATTERN.sub(" ", only_alnum_space).strip()

    def normalize_money_context(self, text: str) -> str:
        """Sua nham chu/so (O/o/I/l/B/S) chi khi chuoi thuc su la ngu canh tien.

        Vi du: "1B5.OOO" -> "185.000".
        Khong sua "BOBO MART" vi chuoi chua ky tu ngoai bang cho phep va
        khong co chu so nao.
        """
        if not text:
            return text

        if not _MONEY_CONTEXT_TOKEN_PATTERN.match(text):
            return text
        if not _HAS_DIGIT_PATTERN.search(text):
            return text

        return text.translate(_MONEY_CONTEXT_TRANSLATION)
