"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Application settings. Missing LLM key is allowed (degraded mode later)."""

    llm_api_key: str | None
    llm_model: str
    embedding_model: str
    index_dir: Path
    corpus_manifest: Path
    allowlist_hosts: tuple[str, ...]
    max_question_chars: int


def _parse_hosts(raw: str) -> tuple[str, ...]:
    hosts = [h.strip().lower() for h in raw.split(",") if h.strip()]
    return tuple(hosts)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings from `.env` (if present) and process environment."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)

    index_dir = Path(
        os.getenv("INDEX_DIR", "data/index")
    )
    corpus_manifest = Path(
        os.getenv("CORPUS_MANIFEST", "data/processed/corpus_manifest.json")
    )
    if not index_dir.is_absolute():
        index_dir = PROJECT_ROOT / index_dir
    if not corpus_manifest.is_absolute():
        corpus_manifest = PROJECT_ROOT / corpus_manifest

    allowlist_raw = os.getenv(
        "ALLOWLIST_HOSTS",
        "www.hdfcfund.com,hdfcfund.com,www.amfiindia.com,www.sebi.gov.in",
    )

    return Settings(
        llm_api_key=os.getenv("LLM_API_KEY") or None,
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
        index_dir=index_dir,
        corpus_manifest=corpus_manifest,
        allowlist_hosts=_parse_hosts(allowlist_raw),
        max_question_chars=int(os.getenv("MAX_QUESTION_CHARS", "500")),
    )
