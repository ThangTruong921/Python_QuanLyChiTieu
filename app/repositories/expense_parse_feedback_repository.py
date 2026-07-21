"""Repository luu bad case / user correction cho Expense Text Parser.

Khong ghi CSV. Chi luu khi need_review=true, overall_confidence thap hon
threshold, hoac khi nguoi dung sua ket qua.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, JSON, Numeric, String, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ExpenseTextParseFeedback(Base):
    __tablename__ = "expense_text_parse_feedback"

    # Integer (khong phai BigInteger) de tuong thich autoincrement rowid
    # cua SQLite trong local/dev. Khi migrate len MySQL/Postgres that su,
    # doi sang BIGINT AUTO_INCREMENT nhu DDL trong README.
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    request_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    raw_text: Mapped[str] = mapped_column(String(500))
    normalized_text: Mapped[str] = mapped_column(String(500))

    predicted_category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    final_category: Mapped[str | None] = mapped_column(String(30), nullable=True)

    predicted_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    final_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    predicted_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    final_note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    category_confidence: Mapped[float] = mapped_column(Numeric(5, 4))
    amount_confidence: Mapped[float] = mapped_column(Numeric(5, 4))
    note_confidence: Mapped[float] = mapped_column(Numeric(5, 4))
    overall_confidence: Mapped[float] = mapped_column(Numeric(5, 4))

    matched_keywords: Mapped[list | None] = mapped_column(JSON, nullable=True)

    need_review: Mapped[bool] = mapped_column(Boolean)
    review_reasons: Mapped[list | None] = mapped_column(JSON, nullable=True)

    user_corrected: Mapped[bool] = mapped_column(Boolean, default=False)

    client_platform: Mapped[str | None] = mapped_column(String(30), nullable=True)
    client_version: Mapped[str | None] = mapped_column(String(30), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class ExpenseParseFeedbackRepository:
    """Luu prediction can review va user correction. Async, khong block event loop."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def save_prediction(
        self,
        *,
        request_id: str,
        user_id: str | None,
        raw_text: str,
        normalized_text: str,
        predicted_category: str | None,
        predicted_amount: int | None,
        predicted_note: str | None,
        category_confidence: float,
        amount_confidence: float,
        note_confidence: float,
        overall_confidence: float,
        matched_keywords: list[str],
        need_review: bool,
        review_reasons: list[str],
        client_platform: str | None,
        client_version: str | None,
    ) -> None:
        row = ExpenseTextParseFeedback(
            request_id=request_id,
            user_id=user_id,
            raw_text=raw_text,
            normalized_text=normalized_text,
            predicted_category=predicted_category,
            predicted_amount=predicted_amount,
            predicted_note=predicted_note,
            category_confidence=category_confidence,
            amount_confidence=amount_confidence,
            note_confidence=note_confidence,
            overall_confidence=overall_confidence,
            matched_keywords=matched_keywords,
            need_review=need_review,
            review_reasons=review_reasons,
            client_platform=client_platform,
            client_version=client_version,
        )
        async with self._session_factory() as session:
            session.add(row)
            await session.commit()

    async def save_user_correction(
        self,
        *,
        request_id: str,
        final_category: str | None,
        final_amount: int | None,
        final_note: str | None,
    ) -> bool:
        """Cap nhat feedback voi ket qua nguoi dung sua. Tra ve user_corrected."""
        async with self._session_factory() as session:
            result = await session.execute(
                select(ExpenseTextParseFeedback)
                .where(ExpenseTextParseFeedback.request_id == request_id)
                .order_by(ExpenseTextParseFeedback.id.desc())
                .limit(1)
            )
            row = result.scalar_one_or_none()

            if row is None:
                # Khong co prediction cu duoc luu (vd confidence cao, khong
                # thuoc dien auto-save) nhung nguoi dung van sua -> tao moi.
                row = ExpenseTextParseFeedback(
                    request_id=request_id,
                    raw_text="",
                    normalized_text="",
                    category_confidence=0,
                    amount_confidence=0,
                    note_confidence=0,
                    overall_confidence=0,
                    need_review=False,
                )
                session.add(row)

            user_corrected = (
                (final_category is not None and final_category != row.predicted_category)
                or (final_amount is not None and final_amount != row.predicted_amount)
                or (final_note is not None and final_note != row.predicted_note)
            )

            row.final_category = final_category
            row.final_amount = final_amount
            row.final_note = final_note
            row.user_corrected = user_corrected

            await session.commit()
            return user_corrected
