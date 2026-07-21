"""Async SQLAlchemy engine/session factory dung chung cho cac repository.

Mac dinh dung SQLite (aiosqlite) cho local/dev. Doi sang MySQL/Postgres
bang cach doi `RECEIPT_DB_URL` (env) ma khong can sua code repository.
"""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(settings.database_url, future=True)


@lru_cache(maxsize=1)
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def init_models() -> None:
    """Tao bang neu chua ton tai (dung cho local/dev; V1 chua dung Alembic)."""
    engine = get_engine()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
