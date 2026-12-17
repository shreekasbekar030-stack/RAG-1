# Mutual Fund FAQ Assistant — Architecture

This document defines how to build the facts-only mutual fund RAG assistant described in [`problemStatement.md`](problemStatement.md). If a product rule changes, update the problem statement first, then this architecture.

The system answers short, checkable questions about five HDFC schemes. Every successful answer is at most three sentences, cites exactly one official URL, and ends with a last-updated footer. Advisory, comparative, and performance-calculation queries are refused.

---

## 1. Design goals

The architecture is driven by accuracy and compliance, not by conversational intelligence.

| Goal | Architectural implication |
| --- | --- |
| Facts only | A policy layer sits in front of generation. Advisory intent never reaches a free-form answer path. |
| Official sources only | The corpus is built from AMC, AMFI, and SEBI documents. Groww URLs identify schemes; they are not citation sources. |
| One citation | Retrieval is constrained to one scheme (or one process topic). Generation must emit a single URL drawn from retrieved metadata. |
| Verifiable brevity | Post-generation validation enforces length, citation count, and footer format. Failures fall back to a templated answer or a refusal. |
| Lightweight | Local vector store, a small corpus, and a simple web UI. No user accounts, chat history stores, or PII collection. |
| Privacy | The request path rejects PAN, Aadhaar, account numbers, OTPs, emails, and phone numbers before retrieval or logging. |

Accuracy over fluency is a hard rule. If the retrieved chunks do not support a fact, the assistant must say the fact is not in the corpus rather than invent it.

---

## 2. Product boundary

### In scope

- Factual queries about the five listed HDFC Direct Growth schemes: expense ratio, exit load, minimum SIP, riskometer, benchmark, AUM-style scheme facts that appear in official documents, and similar objective fields.
- Process queries that official sources cover: downloading statements, capital-gains reports, and related investor-service steps.
- Category-level facts that official sources define, such as the statutory ELSS lock-in period, even though none of the five seed schemes is an ELSS fund.
- Performance queries that must not be answered with calculated returns: respond with a link to the official factsheet only.

### Out of scope

- Buy / sell / hold advice, fund ranking, “which is better,” allocation suggestions.
- Return calculations, trailing-return comparisons, and performance narratives.
- Schemes outside the curated five, unless the question is a general process or regulatory fact that official AMFI/SEBI pages cover.
- Account-specific servicing that would require PAN, folio, or login data.
- Live scraping on every user question.

### Unit of answer

One short factual statement about one scheme or one process, tied to **exactly one** citation and this footer:

```text
Last updated from sources: <date>
```

`<date>` is the corpus document’s `as_of` date (NAV / factsheet / page “as on” date when present). If the source only has a fetch timestamp, use that date and record the distinction in metadata. Do not invent a fresher date than the cited document.

---

## 3. Source-of-truth policy

The problem statement uses Groww scheme URLs as the seed corpus and also requires official public sources (AMC, AMFI, SEBI) with no aggregator websites.

Resolve that by splitting **scheme identity** from **fact citation**.

| Role | Source | Used for |
| --- | --- | --- |
| Scheme catalog | The five Groww URLs in the problem statement | Canonical scheme names, category, Direct Growth plan identity |
| Fact corpus and citations | HDFC Mutual Fund (AMC) pages and PDFs, AMFI, SEBI | Values the assistant is allowed to state and the single source link |
| Educational links on refusal | AMFI investor education or SEBI investor pages | Refusal copy only |
| Performance queries | Official HDFC factsheet PDF or AMC factsheet page | The one allowed citation; no computed returns |

Groww pages may be fetched during corpus setup to map each seed URL to the official HDFC scheme identifier. Groww content must not be embedded as answer evidence and must not appear as the citation on a factual answer.

Selected AMC: **HDFC Mutual Fund**.

| Scheme | Seed URL (identity) | Preferred citation origin |
| --- | --- | --- |
| HDFC Mid Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth | HDFC AMC scheme / factsheet documents |
| HDFC Small Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth | HDFC AMC scheme / factsheet documents |
| HDFC Large Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth | HDFC AMC scheme / factsheet documents |
| HDFC Silver ETF FoF — Direct Growth | https://groww.in/mutual-funds/hdfc-silver-etf-fof-direct-growth | HDFC AMC scheme / factsheet documents |
| HDFC Multi Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth | HDFC AMC scheme / factsheet documents |

Allow-listed citation hosts:

- `*.hdfcfund.com` and other official HDFC AMC document hosts discovered from the AMC site
- `www.amfiindia.com`
- `www.sebi.gov.in`

Any retrieved URL outside this allow-list is dropped before generation.

---

## 4. High-level system

```mermaid
flowchart LR
  subgraph offline [Offline corpus pipeline]
    Seed[Scheme seed list]
    Fetch[Official document fetcher]
    Parse[Parser and normalizer]
    Chunk[Chunker with metadata]
    Embed[Embedding model]
    Store[(Vector index plus fact table)]
    Seed --> Fetch --> Parse --> Chunk --> Embed --> Store
  end

  subgraph online [Online query pipeline]
    UI[Web UI]
    Guard[PII and policy guard]
    Route[Intent router]
    Retrieve[Retriever]
    Gen[Constrained generator]
    Validate[Response validator]
    UI --> Guard --> Route
    Route -->|factual| Retrieve --> Gen --> Validate --> UI
    Route -->|refuse or factsheet-only| Validate --> UI
  end

  Store --> Retrieve
```

Two pipelines share one curated corpus:

1. **Offline ingestion** builds documents, chunks, embeddings, a structured fact table, and a corpus manifest.
2. **Online answering** classifies the query, retrieves evidence, generates or refuses, then validates the contract.

The LLM is a formatter and extractor over retrieved evidence. The structured fact table is the preferred path for scheme-attribute questions. Free retrieval is the fallback for process and loosely worded factual questions.

---

## 5. Logical components

| Component | Responsibility |
| --- | --- |
| `corpus/seed` | Five schemes, official URL map, allow-listed hosts, AMFI/SEBI process URLs |
| `ingest` | Fetch, extract text/tables, normalize fields, write raw and cleaned artifacts |
| `index` | Chunk, embed, persist vectors and metadata, build the fact table |
| `api` | `POST /ask`, `GET /health`, `GET /examples`; no auth, no user store |
| `guard` | PII detection, empty-query rejection, max query length |
| `router` | Classify: `scheme_fact`, `process_fact`, `performance`, `advisory`, `out_of_scope`, `pii`, `unclear` |
| `retriever` | Filter by scheme and fact type, then vector search; return chunks plus citation metadata |
| `answerer` | Fact-table lookup first; LLM generation second; templated refusals always |
| `validator` | Sentence count, single citation, allow-listed URL, footer, no advice phrases |
| `ui` | Welcome, three example questions, disclaimer, question box, answer panel |
| `eval` | Golden questions, refusal cases, citation checks |

Suggested repository layout:

```text
docs/
  problemStatement.md
  architecture.md
data/
  seed/schemes.json
  raw/                  # fetched HTML/PDF, gitignored if large
  processed/            # cleaned docs + fact table
  index/                # vector store files
src/
  ingest/
  index/
  api/
  rag/
  ui/
eval/
  golden.jsonl
  run_eval.py
README.md
.env.example
```

---

## 6. Offline corpus pipeline

### 6.1 Seed catalog

`data/seed/schemes.json` holds one record per scheme:

```json
{
  "scheme_id": "hdfc-mid-cap-direct-growth",
  "display_name": "HDFC Mid Cap Fund — Direct Growth",
  "amc": "HDFC Mutual Fund",
  "plan": "Direct",
  "option": "Growth",
  "category": "Mid Cap",
  "seed_url": "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
  "official_urls": [
    "https://www.hdfcfund.com/..."
  ],
  "factsheet_url": "https://www.hdfcfund.com/..."
}
```

Official URLs are filled during setup by following the AMC site, not by citing the seed URL.

Also seed these non-scheme documents:

- AMFI: investor services, statement / account-statement guidance, ELSS / lock-in education if published on AMFI
- SEBI: mutual fund investor education, riskometer explanation if needed for definitions
- HDFC AMC: SID / KIM / factsheet / FAQ pages for the five schemes
- HDFC AMC: statement download and capital-gains report process pages

### 6.2 Fetch

- Fetch allow-listed URLs only.
- Store the raw bytes, final URL after redirects, HTTP status, `fetched_at`, and content hash.
- Re-fetch on a manual refresh command (`python -m ingest.refresh`). The online path never fetches.
- Rate-limit and identify the client with a polite user agent.
- If a PDF is the canonical factsheet, keep the PDF; do not substitute a third-party HTML mirror.

### 6.3 Parse and normalize

Extractors by type:

| Document type | Extractor | Keep |
| --- | --- | --- |
| AMC HTML scheme page | HTML parser; drop nav, ads, related funds | Scheme facts, dates, official links found on the page |
| Factsheet / KIM / SID PDF | PDF text + table extraction | Expense ratio, exit load, SIP minimum, benchmark, riskometer, lock-in if any |
| AMFI / SEBI HTML | HTML parser | Process steps and regulatory definitions |

Normalization rules:

- Scheme names map to `scheme_id`.
- Percent fields keep the source unit and as-of date (`0.74% as on 30 Nov 2026`).
- Exit load stays as the official clause, not a rewritten rule of thumb.
- Missing fields are stored as missing. They are never imputed from another scheme.
- Direct and Regular plans are distinct. This project’s catalog is Direct Growth only. If a document mixes plans, keep only Direct Growth values.

### 6.4 Structured fact table

Scheme-attribute questions should not depend on the LLM finding a sentence in a chunk. After parse, write `data/processed/facts.jsonl`:

```json
{
  "scheme_id": "hdfc-mid-cap-direct-growth",
  "attribute": "expense_ratio",
  "value": "0.74%",
  "as_of": "2026-11-30",
  "source_url": "https://www.hdfcfund.com/...",
  "source_title": "HDFC Mid-Cap Opportunities Fund factsheet",
  "evidence_span": "Expense Ratio - Direct: 0.74%"
}
```

Minimum attributes per scheme when the official document publishes them:

- `expense_ratio`
- `exit_load`
- `min_sip`
- `min_lumpsum` (if published)
- `riskometer`
- `benchmark`
- `lock_in` (`none` for these five unless an official document states otherwise)
- `factsheet_url`

Process facts use `scheme_id: null` and `attribute` values such as `download_statement` and `capital_gains_report`.

ELSS lock-in is a regulatory fact: `attribute: "elss_lock_in"`, citation from SEBI or AMFI, not from an HDFC equity fund page.

### 6.5 Chunking

Chunking is metadata-heavy because retrieval must stay scheme-faithful.

| Rule | Value |
| --- | --- |
| Split unit | Section or table row group, then sentences if a section is long |
| Target size | 250–400 tokens |
| Overlap | 40–60 tokens |
| Never mix | Two schemes in one chunk; factsheet performance tables with scheme facts if that would tempt return answers |
| Required metadata | `doc_id`, `scheme_id` (nullable), `attribute_hints`, `source_url`, `source_title`, `as_of`, `doc_type` |

Each chunk is citable on its own. The citation URL is the chunk’s `source_url`, which must already be allow-listed.

### 6.6 Embeddings and index

- One embedding model for both chunks and queries.
- Persist a local vector index (Chroma, FAISS, or equivalent) under `data/index/`.
- Store the fact table beside the index so lookup does not require a model call.
- Write `data/processed/corpus_manifest.json` with document count, chunk count, embedding model name, index build time, and min/max `as_of` dates.

Refresh is rebuild-and-swap: build a new index directory, then replace the live pointer. The API reads a single corpus version so answers and footers stay consistent within a process.

---

## 7. Online query pipeline

```mermaid
sequenceDiagram
  participant User
  participant UI
  participant API
  participant Guard
  participant Router
  participant Facts
  participant Retriever
  participant LLM
  participant Validator

  User->>UI: question
  UI->>API: POST /ask
  API->>Guard: PII, length, empty
  alt blocked
    Guard-->>UI: safe error, no retrieval
  else ok
    Guard->>Router: classify intent
    alt advisory, comparison, advice
      Router-->>Validator: refusal template + AMFI/SEBI link
    else performance
      Router->>Facts: official factsheet URL for scheme
      Facts-->>Validator: factsheet-only response
    else scheme or process fact
      Router->>Facts: lookup by scheme and attribute
      alt fact hit
        Facts-->>LLM: one fact record
      else miss
        Facts->>Retriever: filtered vector search
        Retriever-->>LLM: top chunks
      end
      LLM-->>Validator: draft answer
    end
    Validator-->>UI: contract-compliant response
  end
```

### 7.1 API contract

`POST /ask`

Request:

```json
{ "question": "What is the expense ratio of HDFC Mid Cap Fund Direct Growth?" }
```

Response:

```json
{
  "status": "answered",
  "answer": "The Direct Growth plan of HDFC Mid Cap Fund has an expense ratio of 0.74% as on 30 November 2026.",
  "citation": {
    "url": "https://www.hdfcfund.com/...",
    "title": "HDFC Mid-Cap Opportunities Fund factsheet"
  },
  "footer": "Last updated from sources: 30 Nov 2026",
  "disclaimer": "Facts-only. No investment advice.",
  "intent": "scheme_fact"
}
```

`status` is one of `answered`, `refused`, `factsheet_only`, `not_in_corpus`, `blocked_pii`, `error`.

The UI renders `answer`, the single citation, the footer, and the persistent disclaimer. The API does not return model chain-of-thought, raw chunks, or user identifiers.

### 7.2 Guard

Run before routing:

1. Trim and reject empty questions.
2. Cap length (for example 500 characters).
3. Detect PII with conservative patterns:
   - PAN: `[A-Z]{5}[0-9]{4}[A-Z]`
   - Aadhaar: 12 digits, optionally spaced
   - OTP: 4–8 digit codes next to words like OTP
   - Email and Indian mobile numbers
   - Long digit strings that look like folio or account numbers
4. If PII is present, return `blocked_pii`. Do not echo the sensitive span. Do not write the raw question to logs.
5. Log only: timestamp, intent, status, scheme_id if resolved, latency. Never log the question body if the guard flagged PII; for other questions, log a hash plus intent, not a durable transcript store.

### 7.3 Intent router

Use a small, deterministic first pass plus an optional LLM classifier. Deterministic rules win when they fire.

| Intent | Signals | Path |
| --- | --- | --- |
| `advisory` | should I, recommend, better, best fund, invest in, buy, sell, switch, allocate, worth it | Refusal |
| `comparison` | compare returns, which outperformed, higher return | Refusal, unless the user only asks for a factsheet |
| `performance` | returns, CAGR, NAV history, performance, how much did it give | Factsheet-only |
| `scheme_fact` | expense ratio, exit load, SIP, riskometer, benchmark, lock-in of a named in-scope scheme | Fact table, then retrieval |
| `process_fact` | download statement, capital gains report, CAS, account statement | Process documents |
| `regulatory_fact` | ELSS lock-in period as a rule | AMFI/SEBI fact |
| `out_of_scope` | other AMC, other scheme, stock tips | Refusal: facts-only, in-scope schemes only |
| `unclear` | no scheme and no process | Ask one clarifying question that stays facts-only; still no advice |

Scheme resolution:

- Match display name, common short names (`HDFC Mid Cap`, `midcap HDFC`), and `scheme_id`.
- If two schemes match, do not guess. Ask which of the in-scope schemes the user means.
- If no scheme is named and the attribute is scheme-specific, ask for the scheme. Do not answer with a blended value.

### 7.4 Retrieval

For `scheme_fact` after a fact-table miss, or for `process_fact`:

1. Apply metadata filters: `scheme_id` when known; `doc_type` in `{factsheet, kim, sid, amc_page, amfi, sebi}`.
2. Vector search the filtered set, `k = 4` to `6`.
3. Drop chunks whose `source_url` is not allow-listed.
4. If the top chunks disagree on the same attribute, prefer the newest `as_of` factsheet/KIM and do not mix dates in the answer.
5. If nothing relevant remains, return `not_in_corpus` with no fabricated citation.

The retriever returns evidence to the answerer. It does not choose the user-facing citation by itself when the fact table already holds the field; in that case the fact record’s `source_url` is the citation.

### 7.5 Answer generation

**Path A — fact table hit (preferred).**  
Fill a fixed template. The LLM is optional and may only rewrite into at most three sentences without adding fields.

Template:

```text
{scheme_display_name} has {attribute_label} of {value} as on {as_of}.
```

**Path B — retrieval hit.**  
The LLM receives: the question, the intent, the allowed scheme, the chunks, and the response contract. It must quote or closely paraphrase evidence. It must output structured JSON: `answer`, `citation_url`, `as_of`.

**Path C — performance.**  
No retrieval of return figures into the prompt. Response shape:

```text
This assistant does not calculate or compare mutual fund returns. The official factsheet for {scheme} is available from HDFC Mutual Fund.
```

Citation: that scheme’s `factsheet_url`. Footer date: factsheet `as_of`.

**Path D — refusal.**  
No retrieval of scheme opinions. Use a fixed template so refusal tone cannot drift.

Example advisory refusal:

```text
I can only share verified mutual fund facts and cannot advise whether you should invest. For investor education, see the AMFI resource below.
```

Citation: one AMFI or SEBI educational URL. Footer date: that page’s `as_of` or corpus refresh date.

System prompt constraints for the generator:

- Use only the provided evidence.
- Maximum three sentences in `answer`.
- Exactly one URL, copied from evidence metadata.
- No recommendation, ranking, suitability, or predicted return.
- If evidence is insufficient, set `insufficient_evidence: true`.
- Do not mention Groww as a source.

### 7.6 Response validator

The validator is mandatory. A draft that fails is not shown.

Checks:

1. `answer` has 1–3 sentences.
2. Exactly one citation URL, and it is allow-listed.
3. Footer matches `Last updated from sources: <date>`.
4. Disclaimer is present in the UI payload.
5. Banned advice lexicon is absent on `answered` and `factsheet_only` paths: should invest, recommend, best fund, guaranteed, you should buy.
6. Citation URL appears in the retrieved evidence or fact record for this request.
7. Scheme named in the answer matches the resolved `scheme_id` when one was resolved.

On failure: retry generation once with the validation error. If it fails again, return a templated fact-table answer when Path A data exists; otherwise `not_in_corpus`.

---

## 8. Refusal and special-response catalog

Keep copy in `src/rag/responses.py` (or equivalent) so UI and API cannot diverge.

| Case | User-facing behavior | Citation |
| --- | --- | --- |
| Advisory / “should I invest” | Polite refusal; restate facts-only limit | AMFI or SEBI education page |
| “Which fund is better?” | Refuse comparison and recommendation | AMFI or SEBI education page |
| Performance / returns | No numbers computed; point to official factsheet | Scheme factsheet URL |
| Out of scope scheme | Say the assistant covers five HDFC Direct Growth schemes plus official process facts | AMFI mutual fund page |
| Not in corpus | Say the fact is not in the official curated sources | None, or the scheme’s official page without stating a value |
| PII detected | Ask the user to resubmit without personal identifiers | None |
| Unclear scheme | Ask which in-scope scheme | None |

Educational URLs to pin in config (confirm they still resolve during setup):

- AMFI investor corner / mutual fund FAQ pages on `https://www.amfiindia.com`
- SEBI investor education pages on `https://www.sebi.gov.in`

---

## 9. User interface

Minimal single page. No login, no chat history persistence, no analytics cookies required for the first version.

Required elements from the problem statement:

- Welcome message that states the assistant answers facts about the five HDFC schemes.
- Three example questions as clickable prompts, for example:
  1. What is the expense ratio of HDFC Mid Cap Fund Direct Growth?
  2. What is the exit load on HDFC Small Cap Fund Direct Growth?
  3. How do I download my mutual fund account statement?
- Visible disclaimer: `Facts-only. No investment advice.`

Also show, for every completed turn:

- The answer text
- The single source link
- The last-updated footer
- The disclaimer again near the answer

UI behavior:

- Disable submit on empty input.
- Show a short loading state; do not stream tokens in v1 (streaming makes the three-sentence and citation contract harder to validate).
- On refusal, use the same layout so the citation and footer rules still hold.
- Do not collect name, email, PAN, or folio fields anywhere on the page.

A thin FastAPI static UI or a small React/Vite page is enough. Server-side rendering is optional.

---

## 10. Runtime configuration

Environment variables (see `.env.example`):

| Variable | Purpose |
| --- | --- |
| `LLM_API_KEY` | Generator / optional classifier |
| `LLM_MODEL` | Chat model name |
| `EMBEDDING_MODEL` | Embedding model name |
| `INDEX_DIR` | Path to the built vector index |
| `CORPUS_MANIFEST` | Path to manifest |
| `ALLOWLIST_HOSTS` | Citation host allow-list |
| `MAX_QUESTION_CHARS` | Guard limit |

The app must start in a degraded mode if the LLM key is missing: fact-table answers and templated refusals can still run. Retrieval-only generation should then return `not_in_corpus` rather than an unconstrained local guess.

---

## 11. Security, privacy, and compliance controls

| Control | Implementation |
| --- | --- |
| No PII processing | Guard rejects sensitive patterns; UI has no PII fields |
| No secret leakage | Keys only in environment; never committed |
| Citation integrity | Allow-list plus “URL must come from this request’s evidence” |
| Prompt injection | Retrieved text is treated as data; system contract outranks chunk instructions; validator still applies |
| Corpus poisoning | Offline fetch from allow-listed hosts only; content hash in the manifest |
| Logging | No raw PII; no long-term chat store |
| Advice leakage | Router + banned phrase check + refusal templates |

This is a facts FAQ, not a regulated advisory system. The architecture still fails closed: uncertain, advisory, or unsupported questions do not become improvised answers.

---

## 12. Evaluation

Build `eval/golden.jsonl` before calling the project done. Each row: `question`, `expected_intent`, `expected_status`, `must_include`, `must_not_include`, `expected_scheme_id`, `citation_host_allowlist`.

Cover at least:

- One factual question per scheme for expense ratio, exit load, minimum SIP, riskometer, and benchmark.
- ELSS lock-in as a regulatory fact.
- Statement download and capital-gains report process questions.
- Advisory refusals: “Should I invest in this fund?” and “Which fund is better?”
- Performance: “What returns did HDFC Large Cap Fund give last year?” expects `factsheet_only` and no computed return.
- PII: a question that includes a PAN-like token expects `blocked_pii`.
- Unknown scheme: expects out-of-scope or clarification, never a value borrowed from an in-scope fund.
- Citation: every `answered` row has exactly one allow-listed URL and a footer.

Pass bar aligned to the success criteria:

- Factual answers match the fact table / official evidence.
- Zero advisory answers on the refusal set.
- 100% of answered and refused turns include a valid citation and footer, except PII blocks and pure clarification turns.
- UI shows welcome, three examples, and the disclaimer.

Run eval after every corpus refresh. A refresh that changes an expense ratio must change the golden expected value in the same change set.

---

## 13. Suggested implementation stack

Keep the stack small and local-first.

| Layer | Choice | Why |
| --- | --- | --- |
| Language | Python 3.11+ | Ingestion, PDF parse, RAG, eval in one runtime |
| API | FastAPI | Thin `/ask` contract, static UI hosting |
| UI | Server-served HTML or a small Vite page | Minimal interface, easy disclaimer placement |
| Parse | `httpx`, HTML parser, PDF table extractor | Official pages and factsheets |
| Index | Chroma or FAISS | Local, no hosted vector DB required |
| Models | Hosted embedding + chat model via API | Lightweight app; swap models through config |
| Eval | `pytest` + JSONL runner | Repeatable success-criteria checks |

The architecture does not depend on a specific vendor. If the course standardizes on one SDK, keep the router, fact table, and validator unchanged.

---

## 14. Build sequence

1. **Lock sources.** Create `schemes.json`, resolve official HDFC URLs for the five schemes, pin AMFI/SEBI education and process URLs, write the allow-list.
2. **Ingest and fact table.** Fetch, parse, and hand-check expense ratio, exit load, SIP minimum, riskometer, and benchmark for all five schemes against the official documents.
3. **Index.** Chunk, embed, persist, and write the manifest.
4. **Guard, router, refusals.** Implement fail-closed policy before connecting the LLM.
5. **Answer paths.** Fact-table templates first, retrieval generation second, validator last on the same request path.
6. **UI.** Welcome, three examples, disclaimer, citation, footer.
7. **Eval and README.** Golden set, known limitations, setup steps, selected AMC and schemes.

Do not start with an open-ended chat prompt over Groww HTML. That path violates citation, source, and advice constraints even if the demo looks fluent.

---

## 15. Known limitations to carry into the README

- The corpus is a snapshot. Expense ratios, loads, and riskometers change; answers are only as current as the last refresh and the cited `as_of` date.
- Only five HDFC Direct Growth schemes are in the scheme catalog.
- None of those five is an ELSS fund; ELSS lock-in is answered as a regulatory fact, not as a property of the seed schemes.
- Direct and Regular plans have different expense ratios. The assistant answers Direct Growth only.
- PDF table extraction can miss a field; the fact table must be reviewed after ingest.
- The assistant cannot help with folio-level servicing, KYC status, or tax computation for a named investor.
- Groww is the product reference for scheme selection. Official AMC, AMFI, and SEBI documents are the citation sources.

---

## 16. Architecture decisions (locked)

1. **Facts-only RAG with a policy shell.** Classification, templates, and a validator wrap the model.
2. **Hybrid answering.** Structured fact lookup for scheme attributes; vector retrieval for process and residual factual wording.
3. **Groww for identity, official sources for truth.** Seed URLs select schemes; citations come from AMC, AMFI, or SEBI.
4. **One scheme, one citation, three sentences.** Retrieval filters and the response contract enforce this together.
5. **Fail closed.** PII, advice, missing evidence, and validator failure never produce a guessed fact.
6. **No online fetch.** Freshness is an offline refresh problem, which keeps answers reproducible and citations stable.
7. **No user data store.** The service is a stateless FAQ over a curated corpus.
