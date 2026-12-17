"""FastAPI application entrypoint (Phase 0 stub)."""

from __future__ import annotations

from fastapi import FastAPI

from src.config import get_settings

app = FastAPI(
    title="Mutual Fund FAQ Assistant",
    description=(
        "Facts-only FAQ assistant for selected HDFC mutual fund schemes. "
        "No investment advice."
    ),
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check. Works with no corpus and no LLM API key."""
    return {"status": "ok"}


@app.get("/")
def root() -> dict[str, str]:
    """Minimal root payload until the UI lands in a later phase."""
    settings = get_settings()
    return {
        "service": "mf-faq-assistant",
        "disclaimer": "Facts-only. No investment advice.",
        "health": "/health",
        "docs": "/docs",
        "index_dir": str(settings.index_dir),
    }
