"""FastAPI entrypoint. Version 1 chi wiring Expense Text Parser."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.expense_text_routes import router as expense_text_router
from app.core.database import init_models


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_models()
    yield


app = FastAPI(title="Expense Text Parser", version="1.0.0", lifespan=lifespan)
app.include_router(expense_text_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
