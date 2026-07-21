"""Enum dung chung cho toan bo domain (receipt/OCR module va expense text
module). ExpenseCategory dung chung cho ca hai; cac enum con lai duoc dat
ten rieng theo module de tranh nhap nhang.
"""

from __future__ import annotations

from enum import Enum


class ExpenseCategory(str, Enum):
    FOOD = "food"
    HOME = "home"
    CHILDREN = "children"
    UTILITIES = "utilities"
    HEALTH = "health"


# ---------------------------------------------------------------------------
# Receipt/OCR module (app/services/receipt_parser).
# ---------------------------------------------------------------------------


class ReceiptReviewReason(str, Enum):
    EMPTY_TEXT = "empty_text"
    OCR_LOW_CONFIDENCE = "ocr_low_confidence"
    TOTAL_NOT_FOUND = "total_not_found"
    TOTAL_LOW_CONFIDENCE = "total_low_confidence"
    TOTAL_AMBIGUOUS = "total_ambiguous"
    CATEGORY_NOT_FOUND = "category_not_found"
    CATEGORY_LOW_CONFIDENCE = "category_low_confidence"
    CATEGORY_AMBIGUOUS = "category_ambiguous"
    MERCHANT_NOT_FOUND = "merchant_not_found"
    TOO_MANY_NOISE_LINES = "too_many_noise_lines"
    INVALID_MONEY_FORMAT = "invalid_money_format"


class CategoryMatchedBy(str, Enum):
    USER_HISTORY = "user_history"
    MERCHANT_MAPPING = "merchant_mapping"
    MERCHANT_FUZZY = "merchant_fuzzy"
    KEYWORD_SCORING = "keyword_scoring"
    ITEM_KEYWORD = "item_keyword"


class MerchantMatchedBy(str, Enum):
    EXACT_ALIAS = "exact_alias"
    FUZZY_ALIAS = "fuzzy_alias"
    HEURISTIC = "heuristic"


# ---------------------------------------------------------------------------
# Expense Text Parser module (app/services/expense_text_parser). Khong OCR,
# khong merchant, khong bounding box - chi phan tich chuoi text tu do.
# ---------------------------------------------------------------------------


class ExpenseTextReviewReason(str, Enum):
    EMPTY_TEXT = "empty_text"

    AMOUNT_NOT_FOUND = "amount_not_found"
    AMOUNT_LOW_CONFIDENCE = "amount_low_confidence"
    MULTIPLE_AMOUNTS_FOUND = "multiple_amounts_found"
    AMOUNT_AMBIGUOUS = "amount_ambiguous"

    CATEGORY_NOT_FOUND = "category_not_found"
    CATEGORY_LOW_CONFIDENCE = "category_low_confidence"
    CATEGORY_AMBIGUOUS = "category_ambiguous"

    NOTE_EMPTY = "note_empty"
    TEXT_TOO_NOISY = "text_too_noisy"
