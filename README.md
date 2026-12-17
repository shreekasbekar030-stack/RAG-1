# Mutual Fund FAQ Assistant

Facts-only RAG FAQ assistant for selected HDFC Mutual Fund schemes.
**Disclaimer:** `Facts-only. No investment advice.`

This repository is in early bootstrap (Phase 0). Full setup, architecture notes, and known limitations will land in Phase 7.

## Docs

| Document | Purpose |
| --- | --- |
| [`docs/problemStatement.md`](docs/problemStatement.md) | Product scope and constraints |
| [`docs/architecture.md`](docs/architecture.md) | System design |
| [`docs/implementation-plan.md`](docs/implementation-plan.md) | Phase-wise build plan |

## Quick start (Phase 0)

Requires Python 3.11+.

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

python -m pip install --upgrade pip
pip install -e ".[dev]"

copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux

uvicorn src.api.main:app --reload --host 127.0.0.1 --port 8000
```

Then open:

- Health: http://127.0.0.1:8000/health
- API docs: http://127.0.0.1:8000/docs

Expected health response:

```json
{ "status": "ok" }
```

No corpus and no `LLM_API_KEY` are required for `/health`.

## Repository layout

```text
docs/                 Project context and plans
data/seed/            Scheme catalog (Phase 1+)
data/raw/             Fetched official documents (local)
data/processed/       Cleaned docs, fact table, manifest
data/index/           Local vector index
src/ingest/           Offline fetch / parse
src/index/            Chunk / embed / build index
src/api/              FastAPI app
src/rag/              Guard, router, answer, validate
src/ui/               Minimal UI assets
eval/                 Golden questions and eval runner
```

## Next

Implement **Phase 1 — Source lock and seed catalog** as described in [`docs/implementation-plan.md`](docs/implementation-plan.md).
