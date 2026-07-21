"""CLI: doc bang `expense_text_parse_feedback` va in bao cao calibration +
goi y keyword con thieu. Logic tinh toan thuan nam trong
`app.services.expense_text_parser.feedback_insights` (co unit test rieng).

Chay:
    python scripts/feedback_analytics.py [--min-count 2]

QUAN TRONG: Day la tool PHAN TICH DU LIEU THAT, khong phai nguon accuracy
gia dinh. Voi vai chuc ban ghi demo/test, cac con so KHONG phan anh do
chinh xac thuc te cua he thong - chi du de kiem tra tool chay dung. Can
luong feedback that tu production (hang tram/nghin ban ghi) de cac ket
luan calibration/goi y keyword co y nghia thong ke.
"""

from __future__ import annotations

import argparse
import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.repositories.expense_parse_feedback_repository import (
    ExpenseTextParseFeedback,
)
from app.services.expense_text_parser.feedback_insights import (
    MIN_ROWS_FOR_MEANINGFUL_CALIBRATION,
    FeedbackRow,
    compute_calibration,
    compute_keyword_suggestions,
    load_existing_keyword_match_keys,
)


async def fetch_feedback_rows() -> list[FeedbackRow]:
    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(select(ExpenseTextParseFeedback))
        orm_rows = result.scalars().all()
    return [
        FeedbackRow(
            overall_confidence=float(row.overall_confidence),
            user_corrected=row.user_corrected,
            predicted_category=row.predicted_category,
            final_category=row.final_category,
            raw_text=row.raw_text,
            normalized_text=row.normalized_text,
        )
        for row in orm_rows
    ]


def print_calibration_report(rows: list[FeedbackRow]) -> None:
    stats = compute_calibration(rows)
    print("=== Confidence calibration (overall_confidence vs user_corrected) ===")
    print(f"{'bucket':<14}{'n':>6}{'corrected':>12}{'corrected_rate':>16}")
    for stat in stats:
        lo, hi = stat.bucket
        print(f"[{lo:.1f}, {hi:.1f})  {stat.total:>6}{stat.corrected:>12}{stat.corrected_rate:>15.1%}")

    total_n = sum(stat.total for stat in stats)
    print(f"\nTong so ban ghi: {total_n}")
    if total_n < MIN_ROWS_FOR_MEANINGFUL_CALIBRATION:
        print(
            f"CANH BAO: chi co {total_n} ban ghi (< {MIN_ROWS_FOR_MEANINGFUL_CALIBRATION}) "
            "- chua du de ket luan calibration co y nghia thong ke. Can nhieu "
            "feedback that tu production hon."
        )
    else:
        print(
            "Goi y: neu 1 bucket confidence cao (vd [0.9,1.0)) van co corrected_rate "
            "cao bat thuong, threshold need_review hoac trong so scoring can duoc "
            "ha xuong (he thong dang qua tu tin)."
        )


def print_keyword_suggestions(rows: list[FeedbackRow], min_count: int) -> None:
    settings = get_settings()
    existing = load_existing_keyword_match_keys(
        settings.config_data_dir / "category_rules.json",
        settings.config_data_dir / "text_aliases.json",
    )
    token_counts = compute_keyword_suggestions(rows, existing)

    print("\n=== Goi y keyword/phrase con thieu (tu cac truong hop user sua category) ===")
    any_found = False
    for category, counter in token_counts.items():
        frequent = [(token, count) for token, count in counter.most_common() if count >= min_count]
        if not frequent:
            continue
        any_found = True
        print(f"\n[{category}] - tu con lai chua co trong category_rules.json/text_aliases.json:")
        for token, count in frequent:
            print(f"  {token!r:<20} xuat hien {count} lan trong cac correction")

    if not any_found:
        print(
            "(chua du du lieu de goi y - can nhieu user correction hon, "
            f"hoac giam --min-count xuong duoi {min_count})"
        )
    print(
        "\nLUU Y: day chi la GOI Y tu tan suat tu, KHONG tu dong ghi vao JSON. "
        "Nguoi phu trach noi dung phai xem xet tung tu truoc khi them vao "
        "category_rules.json/text_aliases.json (tranh them tu nhieu nghia/gay nham lan)."
    )


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--min-count",
        type=int,
        default=2,
        help="So lan toi thieu 1 tu phai xuat hien trong correction de duoc goi y (mac dinh 2)",
    )
    args = parser.parse_args()

    rows = await fetch_feedback_rows()
    if not rows:
        print("Bang expense_text_parse_feedback dang RONG - chua co feedback nao de phan tich.")
        return

    print_calibration_report(rows)
    print_keyword_suggestions(rows, min_count=args.min_count)


if __name__ == "__main__":
    asyncio.run(main())
