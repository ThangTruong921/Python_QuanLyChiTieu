"""Unit test cho feedback_insights (calibration + keyword suggestion).

Khong phu thuoc database that: dung FeedbackRow dataclass thuan.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.services.expense_text_parser.feedback_insights import (
    FeedbackRow,
    bucket_for,
    compute_calibration,
    compute_keyword_suggestions,
    extract_unknown_tokens,
    load_existing_keyword_match_keys,
)


def test_bucket_for_boundaries() -> None:
    assert bucket_for(0.0) == (0.0, 0.5)
    assert bucket_for(0.49) == (0.0, 0.5)
    assert bucket_for(0.5) == (0.5, 0.6)
    assert bucket_for(0.95) == (0.9, 1.0)
    assert bucket_for(1.0) == (0.9, 1.0)  # khong co bucket rieng cho dung 1.0


def test_compute_calibration_counts_corrected_per_bucket() -> None:
    rows = [
        FeedbackRow(0.95, False, "food", None, "a", "a"),
        FeedbackRow(0.95, True, "food", "home", "b", "b"),
        FeedbackRow(0.3, True, "food", "health", "c", "c"),
    ]
    stats = compute_calibration(rows)
    high_bucket = next(s for s in stats if s.bucket == (0.9, 1.0))
    assert high_bucket.total == 2
    assert high_bucket.corrected == 1
    assert high_bucket.corrected_rate == 0.5

    low_bucket = next(s for s in stats if s.bucket == (0.0, 0.5))
    assert low_bucket.total == 1
    assert low_bucket.corrected == 1


def test_extract_unknown_tokens_excludes_money_leftover() -> None:
    """Bug da phat hien va fix: token con sot dang so tien nhu '35k' khong
    duoc goi y lam category keyword."""
    tokens = extract_unknown_tokens("an sang 35k", known_phrases=set())
    assert "35k" not in tokens
    assert "an" in tokens
    assert "sang" in tokens


def test_extract_unknown_tokens_excludes_known_phrases() -> None:
    tokens = extract_unknown_tokens("an sang nay", known_phrases={"an sang"})
    assert "an" not in tokens
    assert "sang" not in tokens
    assert "nay" in tokens


def test_extract_unknown_tokens_excludes_pure_digits() -> None:
    tokens = extract_unknown_tokens("mua 2 hop sua", known_phrases=set())
    assert "2" not in tokens


def test_compute_keyword_suggestions_only_considers_category_corrections() -> None:
    rows = [
        # user sua category food -> children: token "abc" la ung vien.
        FeedbackRow(0.3, True, "food", "children", "abc xyz", "abc xyz"),
        # user chi sua amount/note, khong doi category -> bo qua.
        FeedbackRow(0.3, True, "food", "food", "abc xyz", "abc xyz"),
        # khong co user_corrected -> bo qua.
        FeedbackRow(0.3, False, "food", "children", "abc xyz", "abc xyz"),
    ]
    suggestions = compute_keyword_suggestions(rows, existing_keywords={})
    assert suggestions["children"]["abc"] == 1
    assert suggestions["children"]["xyz"] == 1
    assert "food" not in suggestions


def test_load_existing_keyword_match_keys_reads_real_config() -> None:
    settings = get_settings()
    existing = load_existing_keyword_match_keys(
        settings.config_data_dir / "category_rules.json",
        settings.config_data_dir / "text_aliases.json",
    )
    assert "food" in existing
    assert len(existing["food"]) > 0
