# Mutual Fund FAQ Assistant — Implementation Plan

Phase-wise plan for building the facts-only RAG assistant defined in [`architecture.md`](architecture.md) and scoped by [`problemStatement.md`](problemStatement.md).

Rules for this plan:

- Each phase has an exit criterion. Do not start the next phase until the previous one passes.
- Prefer the fact table and templates over free-form generation.
- Groww URLs identify schemes. Citations come only from HDFC AMC, AMFI, and SEBI.
- Fail closed: PII, advice, missing evidence, and validator failures never produce a guessed fact.

---

## Overview

| Phase | Name | Outcome |
| --- | --- | --- |
| 0 | Project bootstrap | Runnable repo skeleton, config, and folder layout |
| 1 | Source lock and seed catalog | Official URLs, allow-list, and scheme identity map |
| 2 | Ingest and structured fact table | Fetched docs plus hand-checked `facts.jsonl` |
| 3 | Chunk, embed, and index | Local vector index and corpus manifest |
| 4 | Guard, router, and refusals | Fail-closed policy path with no LLM required |
| 5 | Answer paths and validator | Fact-table, retrieval, performance, and refusal answers |
| 6 | API and minimal UI | End-to-end ask flow with disclaimer and examples |
| 7 | Evaluation, README, and polish | Golden eval, setup docs, and known limitations |

Suggested stack (from architecture): Python 3.11+, FastAPI, local Chroma or FAISS, hosted embedding + chat model via env config, `pytest` + JSONL eval.

---

## Phase 0 — Project bootstrap

**Goal:** Create a clean, runnable skeleton so later phases drop into known paths.

### Tasks

1. Create the repository layout from architecture §5:

   ```text
   docs/
   data/seed/
   data/raw/
   data/processed/
   data/index/
   src/ingest/
   src/index/
   src/api/
   src/rag/
   src/ui/
   eval/
   ```

2. Add Python packaging basics: `pyproject.toml` or `requirements.txt`, `src` as the import root, and a virtualenv workflow.
3. Add `.env.example` with:
   - `LLM_API_KEY`
   - `LLM_MODEL`
   - `EMBEDDING_MODEL`
   - `INDEX_DIR`
   - `CORPUS_MANIFEST`
   - `ALLOWLIST_HOSTS`
   - `MAX_QUESTION_CHARS`
4. Add `.gitignore` for `.env`, `data/raw/`, local index files, and `__pycache__/`.
5. Add a stub FastAPI app with `GET /health` returning `{ "status": "ok" }`.
6. Add a short root `README.md` placeholder that points to the docs (full README is Phase 7).

### Deliverables

- Folder tree matches architecture.
- `uvicorn` (or equivalent) serves `/health`.
- `.env.example` committed; secrets never committed.

### Exit criteria

- Fresh clone + venv + install + `GET /health` works with no corpus and no API key.

### Depends on

- Nothing.

---

## Phase 1 — Source lock and seed catalog

**Goal:** Freeze scheme identity and citation hosts before any scraping or answering.

### Tasks

1. Create `data/seed/schemes.json` for the five HDFC Direct Growth schemes:
   - HDFC Mid Cap Fund
   - HDFC Small Cap Fund
   - HDFC Large Cap Fund
   - HDFC Silver ETF FoF
   - HDFC Multi Cap Fund
2. For each scheme, fill:
   - `scheme_id`
   - `display_name`
   - `seed_url` (Groww identity only)
   - `official_urls` (HDFC AMC pages)
   - `factsheet_url` (official factsheet PDF or AMC page)
3. Create `data/seed/process_sources.json` (or equivalent) with:
   - AMFI statement / investor-service URLs
   - SEBI investor-education URLs
   - HDFC AMC process pages for statements and capital-gains reports
   - AMFI/SEBI URL for ELSS lock-in as a regulatory fact
4. Create `data/seed/allowlist.json` for citation hosts:
   - `*.hdfcfund.com` and other official HDFC hosts found during URL resolution
   - `www.amfiindia.com`
   - `www.sebi.gov.in`
5. Create `data/seed/education_links.json` for refusal citations.
6. Write a small loader that validates:
   - every scheme has `scheme_id`, `seed_url`, at least one `official_url`, and a `factsheet_url`
   - every citation URL host is allow-listed
   - Groww hosts are never in the citation allow-list

### Deliverables

- Populated seed JSON files.
- Seed validation script or unit test.
- Short note in docs or comments listing which official pages were chosen and when they were checked.

### Exit criteria

- All five schemes resolve to live official HDFC URLs.
- Education and process URLs resolve.
- Validation fails if a Groww URL is proposed as a citation source.

### Depends on

- Phase 0.

### Notes

- Groww may be opened once to map scheme names. Do not store Groww HTML as answer evidence.
- If an official URL moves, update the seed files before ingest.

---

## Phase 2 — Ingest and structured fact table

**Goal:** Offline-fetch official documents and build the preferred answer store: `facts.jsonl`.

### Tasks

1. Implement `src/ingest/fetch.py`:
   - Fetch allow-listed URLs only
   - Save raw bytes under `data/raw/`
   - Record final URL, status, `fetched_at`, and content hash
   - Rate-limit and use a polite user agent
2. Implement HTML and PDF parsers:
   - AMC HTML: keep scheme facts; drop nav, ads, related funds
   - Factsheet / KIM / SID PDF: extract tables and key clauses
   - AMFI / SEBI HTML: keep process steps and regulatory definitions
3. Normalize to Direct Growth only. If a document mixes Direct and Regular, keep Direct values only.
4. Build `data/processed/facts.jsonl` with at least these attributes per scheme when published:
   - `expense_ratio`
   - `exit_load`
   - `min_sip`
   - `min_lumpsum` (if published)
   - `riskometer`
   - `benchmark`
   - `lock_in`
   - `factsheet_url`
5. Add process and regulatory facts:
   - `download_statement`
   - `capital_gains_report`
   - `elss_lock_in` (from AMFI/SEBI, `scheme_id: null`)
6. Hand-check every fact against the official document. Do not impute a missing field from another scheme.
7. Add `python -m ingest.refresh` (or equivalent) as a manual rebuild entrypoint. Online answering must never fetch.
8. Write cleaned document artifacts under `data/processed/docs/` for later chunking.

### Deliverables

- Raw fetch archive under `data/raw/` (gitignored if large).
- `data/processed/facts.jsonl`.
- Parser tests on at least one HTML page and one PDF fixture.
- A checklist that all five schemes have the minimum attributes filled or explicitly marked missing.

### Exit criteria

- Fact table covers expense ratio, exit load, min SIP, riskometer, and benchmark for all five schemes, or documents the missing field with no invented value.
- Every fact row has `source_url`, `source_title`, `as_of`, and `evidence_span`.
- No Groww URL appears as `source_url`.

### Depends on

- Phase 1.

### Risk and mitigation

- PDF tables can parse incorrectly. Mitigation: hand-verify after ingest; keep `evidence_span` for audit.
- Pages change. Mitigation: content hash + manual refresh command.

---

## Phase 3 — Chunk, embed, and index

**Goal:** Build the retrieval fallback and a versioned corpus manifest.

### Tasks

1. Implement chunking in `src/index/chunk.py`:
   - Target 250–400 tokens, 40–60 overlap
   - Split by section or table group first
   - Never mix two schemes in one chunk
   - Prefer keeping performance tables out of scheme-fact chunks
2. Attach required metadata to every chunk:
   - `doc_id`, `scheme_id` (nullable), `attribute_hints`, `source_url`, `source_title`, `as_of`, `doc_type`
3. Embed chunks with one configured embedding model.
4. Persist a local vector index under `data/index/` (Chroma or FAISS).
5. Copy or symlink the fact table beside the index so lookup needs no model call.
6. Write `data/processed/corpus_manifest.json` with:
   - document count, chunk count
   - embedding model name
   - index build time
   - min/max `as_of`
   - content hashes or corpus version id
7. Implement rebuild-and-swap: write a new index directory, then atomically point `INDEX_DIR` / live pointer at it.
8. Add a smoke test: retrieve “expense ratio” for one known scheme and assert the top chunk’s `scheme_id` matches.

### Deliverables

- Built local index.
- Corpus manifest.
- Index build CLI: `python -m index.build`.
- Retrieval smoke test.

### Exit criteria

- Index loads without network access.
- Filtered retrieval by `scheme_id` returns only that scheme’s chunks.
- Chunks with non-allow-listed URLs cannot be written into the live index.

### Depends on

- Phase 2.

---

## Phase 4 — Guard, router, and refusals

**Goal:** Enforce the policy shell before generation exists.

### Tasks

1. Implement `src/rag/guard.py`:
   - Trim and reject empty questions
   - Enforce `MAX_QUESTION_CHARS` (default 500)
   - Detect PAN, Aadhaar, OTP-like codes, email, Indian mobile numbers, and long folio/account-like digit strings
   - On hit, return `blocked_pii` without echoing the sensitive span
2. Implement safe logging:
   - Log timestamp, intent, status, resolved `scheme_id`, latency
   - Never log raw questions that failed the PII guard
   - For other questions, prefer a hash + intent over a durable transcript store
3. Implement `src/rag/router.py` with deterministic rules first:
   - `advisory`, `comparison`, `performance`, `scheme_fact`, `process_fact`, `regulatory_fact`, `out_of_scope`, `unclear`
4. Implement scheme resolution against `schemes.json` short names and display names.
   - Ambiguous match → ask which in-scope scheme
   - Missing scheme on a scheme-specific attribute → ask for the scheme
5. Implement `src/rag/responses.py` templates for:
   - advisory refusal
   - comparison refusal
   - performance → factsheet-only
   - out of scope
   - not in corpus
   - blocked PII
   - unclear scheme
6. Wire a pipeline stub that runs Guard → Router → Template and returns the architecture response shape, still without LLM generation.
7. Unit-test the golden refusal and PII cases from architecture §12.

### Deliverables

- Guard, router, response templates, and unit tests.
- Pipeline function that can refuse and block without embeddings or an LLM key.

### Exit criteria

- “Should I invest in this fund?” → `refused` + AMFI/SEBI education link + footer.
- “Which fund is better?” → `refused`.
- Returns questions → `factsheet_only` when a scheme resolves.
- PAN-like input → `blocked_pii` and no raw question in logs.
- Deterministic rules win over any later optional LLM classifier.

### Depends on

- Phase 1 for scheme and education URLs.
- Phase 0 for package layout.
- Factsheet URLs from Phase 1/2 for performance responses.

---

## Phase 5 — Answer paths and validator

**Goal:** Produce contract-compliant answers for factual questions.

### Tasks

1. Implement fact-table lookup (`Path A`):
   - Resolve scheme + attribute
   - Fill the fixed template
   - Citation and footer come from the fact record
2. Implement retriever (`Path B` support):
   - Metadata filter by `scheme_id` and `doc_type`
   - Vector search `k = 4..6`
   - Drop non-allow-listed URLs
   - Prefer newest `as_of` when evidence conflicts
3. Implement constrained LLM generation for retrieval hits:
   - Prompt receives question, intent, allowed scheme, chunks, and response contract
   - Model returns structured JSON: `answer`, `citation_url`, `as_of`, `insufficient_evidence`
   - Prompt forbids advice, rankings, Groww citations, and invented fields
4. Keep performance (`Path C`) and refusal (`Path D`) on templates only. Do not retrieve return figures into the prompt.
5. Implement `src/rag/validator.py` checks:
   - 1–3 sentences
   - exactly one allow-listed citation
   - footer format `Last updated from sources: <date>`
   - disclaimer present in payload
   - banned advice lexicon absent on answer/factsheet paths
   - citation URL must come from this request’s evidence or fact record
   - scheme name consistency when a scheme was resolved
6. On validation failure: retry generation once; then fall back to Path A template if available; else `not_in_corpus`.
7. Support degraded mode: if `LLM_API_KEY` is missing, Path A and templates still work; Path B returns `not_in_corpus` instead of guessing.
8. Integration-test one scheme_fact, one process_fact, one regulatory_fact, one performance, one refusal, one not_in_corpus.

### Deliverables

- `ask(question) -> response` pipeline covering all statuses:
  - `answered`, `refused`, `factsheet_only`, `not_in_corpus`, `blocked_pii`, `error`
- Validator unit tests.
- Degraded-mode test without an LLM key.

### Exit criteria

- Expense-ratio style questions answer from the fact table without requiring the LLM.
- Process questions can answer via retrieval + validated generation when the LLM is configured.
- No answered response ships without one allow-listed citation and a footer.
- Advisory and performance paths never call the free-form generator over return tables.

### Depends on

- Phases 2–4.

---

## Phase 6 — API and minimal UI

**Goal:** Expose the pipeline through a thin API and a compliance-safe UI.

### Tasks

1. Implement API routes:
   - `POST /ask` with `{ "question": "..." }`
   - `GET /health`
   - `GET /examples` returning the three example questions
2. Keep the response payload exactly as architecture §7.1. Do not return chain-of-thought, raw chunks, or user identifiers.
3. Build a minimal single-page UI (`src/ui/` served by FastAPI static files or a small Vite page) with:
   - Welcome message naming the five HDFC schemes
   - Three clickable example questions
   - Visible disclaimer: `Facts-only. No investment advice.`
   - Question input and submit
   - Answer panel showing answer text, one source link, footer, and disclaimer again
4. UI behavior:
   - Disable submit when empty
   - Show a simple loading state
   - No streaming in v1
   - No login, chat history store, analytics cookies, or PII fields
5. Manual UI checklist against problem-statement success criteria.

### Deliverables

- Working local web app.
- API docs via FastAPI `/docs` or equivalent.
- Screenshot or short demo notes optional.

### Exit criteria

- From the UI, a user can ask an example question and see a cited answer with footer and disclaimer.
- Refusal and factsheet-only paths render in the same layout.
- No UI field collects PAN, Aadhaar, email, phone, or folio.

### Depends on

- Phase 5.

---

## Phase 7 — Evaluation, README, and polish

**Goal:** Prove the success criteria and package the project for handoff.

### Tasks

1. Build `eval/golden.jsonl` covering at least:
   - Per-scheme factual questions for expense ratio, exit load, min SIP, riskometer, and benchmark
   - ELSS lock-in regulatory fact
   - Statement download and capital-gains report
   - Advisory refusals
   - Performance → `factsheet_only`
   - PII → `blocked_pii`
   - Unknown scheme → out of scope or clarification
   - Citation and footer presence on answered/refused turns
2. Implement `eval/run_eval.py` that checks `expected_intent`, `expected_status`, `must_include`, `must_not_include`, `expected_scheme_id`, and citation host allow-list.
3. Set the pass bar:
   - Factual answers match the fact table / official evidence
   - Zero advisory answers on the refusal set
   - Valid citation + footer on answered and refused turns (except PII blocks and pure clarifications)
   - UI requirements present
4. Write the full `README.md`:
   - Setup instructions
   - Selected AMC and schemes
   - Architecture overview (RAG approach)
   - How to refresh the corpus
   - Known limitations from architecture §15
   - Disclaimer snippet
5. Final polish:
   - Confirm degraded mode still works
   - Confirm `.env` is not committed
   - Confirm Groww never appears as a citation
   - Run eval after a corpus refresh dry run and update golden values if facts changed

### Deliverables

- Golden eval set and runner.
- Complete README.
- Phase completion checklist signed off against problem-statement success criteria.

### Exit criteria

- `eval/run_eval.py` passes on the golden set.
- README alone is enough for a new developer to set up, refresh corpus, and run the UI.
- Project meets:
  - accurate factual retrieval
  - facts-only responses
  - valid source citations
  - proper advisory refusals
  - clean minimal UI

### Depends on

- Phases 0–6.

---

## Cross-phase checklist

Use this as a standing gate on every pull request or milestone:

| Gate | Requirement |
| --- | --- |
| Sources | Citations only from allow-listed AMC / AMFI / SEBI hosts |
| Identity | Groww used for scheme selection only |
| Contract | ≤3 sentences, exactly one citation, last-updated footer |
| Advice | No recommendations, rankings, or suitability language |
| Performance | Factsheet link only; no calculated returns |
| Privacy | No PAN / Aadhaar / account / OTP / email / phone processing |
| Freshness | Online path never fetches; refresh is offline rebuild-and-swap |
| Failure mode | Missing evidence → `not_in_corpus`, never a guess |

---

## Suggested milestone schedule

This is a planning aid, not a commitment. Adjust to available time.

| Milestone | Phases | Focus |
| --- | --- | --- |
| M1 | 0–1 | Skeleton and locked sources |
| M2 | 2–3 | Corpus truth: facts + index |
| M3 | 4–5 | Safe answering pipeline |
| M4 | 6–7 | Product surface + proof |

A practical sequencing tip from architecture §14: do not start with an open-ended chat prompt over Groww HTML. That path can look demos-ready while violating citation, source, and advice constraints.

---

## Definition of done

The project is done when all of the following are true:

1. The five HDFC Direct Growth schemes answer core scheme facts from the curated official corpus.
2. Process questions for statements / capital-gains and the ELSS lock-in regulatory fact work with valid citations.
3. Advisory and comparison questions are refused politely with an AMFI or SEBI educational link.
4. Performance questions return only the official factsheet path.
5. Every successful or refused answer shown to the user includes one source link and the last-updated footer, except PII blocks and clarification-only turns.
6. The UI shows the welcome message, three example questions, and `Facts-only. No investment advice.`
7. Golden eval passes, and the README documents setup, AMC/schemes, architecture, and limitations.

---

## Open decisions to resolve during Phase 0–1

Resolve these early so later phases do not churn:

1. Embedding and chat model providers (keep swappable through env vars).
2. Vector store choice: Chroma vs FAISS.
3. UI approach: FastAPI-served HTML vs small Vite page.
4. Exact AMFI/SEBI education URLs to pin for refusals.
5. Whether attribute extraction is fully automatic or semi-manual with a reviewed override file for `facts.jsonl`.

Once chosen, record the decisions in the README or a short `docs/decisions.md` and keep the router, fact table, and validator unchanged.
