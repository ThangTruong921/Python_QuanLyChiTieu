"""Cac hang so nghiep vu co dinh (khong phai threshold co the tune)."""

from __future__ import annotations

from app.domain.enums import ExpenseCategory

CATEGORY_DISPLAY_NAMES: dict[str, str] = {
    ExpenseCategory.FOOD.value: "Ăn uống",
    ExpenseCategory.HOME.value: "Nhà cửa",
    ExpenseCategory.CHILDREN.value: "Con cái",
    ExpenseCategory.UTILITIES.value: "Tiện ích",
    ExpenseCategory.HEALTH.value: "Sức khỏe",
}

CATEGORY_NOTE_TEMPLATES: dict[str, str] = {
    ExpenseCategory.FOOD.value: "Chi tiêu ăn uống",
    ExpenseCategory.HOME.value: "Chi tiêu nhà cửa",
    ExpenseCategory.CHILDREN.value: "Chi tiêu cho con cái",
    ExpenseCategory.UTILITIES.value: "Thanh toán tiện ích",
    ExpenseCategory.HEALTH.value: "Chi tiêu sức khỏe",
}

CATEGORY_MERCHANT_NOTE_PREFIX: dict[str, str] = {
    ExpenseCategory.FOOD.value: "Mua sắm tại",
    ExpenseCategory.HOME.value: "Mua đồ gia dụng tại",
    ExpenseCategory.CHILDREN.value: "Chi tiêu cho con tại",
    ExpenseCategory.UTILITIES.value: "Thanh toán tiện ích tại",
    ExpenseCategory.HEALTH.value: "Chi phí sức khỏe tại",
}

CATEGORY_WEIGHTS: dict[str, float] = {
    "user_history": 1.00,
    "merchant_exact": 0.95,
    "merchant_fuzzy": 0.80,
    "high_weight_keyword": 0.45,
    "medium_weight_keyword": 0.25,
    "item_keyword": 0.20,
}

# Trong so cho Expense Text Parser (khong OCR, khong merchant). Rieng biet
# voi CATEGORY_WEIGHTS o tren vi thang diem va y nghia khac nhau.
EXPENSE_TEXT_CATEGORY_WEIGHTS: dict[str, float] = {
    "exact_phrase": 1.00,
    "strong_keyword": 0.70,
    "medium_keyword": 0.35,
    "alias_match": 0.60,
    "fuzzy_phrase": 0.45,
    "negative_phrase": -1.00,
    "user_history": 1.10,
}

CURRENCY_VND = "VND"

# Cac dong ky thuat khong duoc dung lam merchant hoac note.
NOISE_LINE_PATTERNS: tuple[str, ...] = (
    "hóa đơn bán hàng",
    "hoa don ban hang",
    "hóa đơn giá trị gia tăng",
    "hoa don gia tri gia tang",
    "mã hóa đơn",
    "ma hoa don",
    "mã giao dịch",
    "ma giao dich",
    "mã số thuế",
    "ma so thue",
    "mst",
    "thu ngân",
    "thu ngan",
    "quầy",
    "quay so",
    "hotline",
    "website",
    "email",
)
