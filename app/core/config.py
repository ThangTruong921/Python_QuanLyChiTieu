"""Cau hinh tap trung cho toan bo threshold nghiep vu.

Tat ca threshold co the tune phai nam trong module nay, khong hard-code
rai rac trong cac service khac.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RECEIPT_", env_file=".env", extra="ignore")

    # ---- Duong dan config data ----
    config_data_dir: Path = Path(__file__).resolve().parent.parent / "config_data"

    # ---- Database (feedback repositories) ----
    database_url: str = "sqlite+aiosqlite:///./data/app_feedback.db"

    # ---- Gioi han request ----
    max_raw_text_length: int = 20_000
    max_blocks: int = 500
    max_block_text_length: int = 500

    # ---- Money parser ----
    money_high_confidence_score: float = 0.85
    money_review_score: float = 0.65
    line_y_tolerance: float = 0.02
    receipt_bottom_zone_ratio: float = 0.30
    money_min_reasonable_amount: int = 1_000
    money_max_reasonable_amount: int = 200_000_000

    money_score_weight_keyword: float = 0.40
    money_score_weight_position: float = 0.15
    money_score_weight_alignment: float = 0.15
    money_score_weight_ocr_confidence: float = 0.15
    money_score_weight_consistency: float = 0.15
    money_ambiguous_gap: float = 0.08

    # ---- Merchant parser ----
    merchant_top_block_ratio: float = 0.20
    fuzzy_merchant_threshold: float = 86.0
    fuzzy_merchant_max_candidates: int = 50

    # ---- Category classifier ----
    category_ambiguous_gap: float = 0.10
    category_negative_penalty_factor: float = 0.35

    # ---- Confidence weights ----
    confidence_weight_total: float = 0.45
    confidence_weight_category: float = 0.30
    confidence_weight_note: float = 0.15
    confidence_weight_merchant: float = 0.10
    confidence_max_value: float = 0.99

    # ---- Review thresholds ----
    review_total_confidence_min: float = 0.75
    review_category_confidence_min: float = 0.70
    review_overall_confidence_min: float = 0.72
    review_ocr_avg_confidence_min: float = 0.45
    review_noise_line_ratio_max: float = 0.70

    # ---- Feedback persistence ----
    feedback_save_overall_confidence_max: float = 0.72

    # ---- Note builder ----
    note_max_length: int = 100
    note_item_min_confidence: float = 0.55

    # ---- Logging ----
    log_raw_text_in_info: bool = False

    # =========================================================================
    # Expense Text Parser (module doc lap, khong OCR/merchant/bounding box).
    # =========================================================================

    # ---- Gioi han request ----
    text_max_length: int = 500

    # ---- Money parser (Vietnamese informal shorthand: k/tr/nghin...) ----
    text_money_min_reasonable_amount: int = 1_000
    text_money_max_reasonable_amount: int = 500_000_000
    text_money_ambiguous_gap: float = 0.08
    text_money_confidence_million: float = 0.97
    text_money_confidence_thousand: float = 0.97
    text_money_confidence_currency_suffix: float = 0.93
    text_money_confidence_grouped: float = 0.85
    text_money_confidence_bare_fallback: float = 0.55

    # ---- Category classifier ----
    text_category_ambiguous_gap: float = 0.20
    text_fuzzy_phrase_threshold: float = 85.0
    text_fuzzy_phrase_max_candidates: int = 100
    text_fuzzy_phrase_max_confidence: float = 0.75

    # ---- Confidence weights ----
    text_confidence_weight_amount: float = 0.45
    text_confidence_weight_category: float = 0.40
    text_confidence_weight_note: float = 0.15
    text_confidence_max_value: float = 0.99

    # ---- Review thresholds ----
    text_review_amount_confidence_min: float = 0.75
    text_review_category_confidence_min: float = 0.70
    text_review_overall_confidence_min: float = 0.72

    # ---- Note extractor ----
    text_note_max_length: int = 200

    # ---- Feedback persistence ----
    text_feedback_save_overall_confidence_max: float = 0.72


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
