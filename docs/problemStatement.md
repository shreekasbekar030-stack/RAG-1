# Mutual Fund FAQ Assistant — Project Context

This document is the source of context for the project. Later work — corpus ingestion, retrieval, prompting, refusal handling, and the UI — should stay consistent with it. If a decision here changes, update this file first.

## Project

Build a facts-only FAQ assistant for mutual fund schemes, using Groww as the reference product context. The assistant answers objective, verifiable queries about mutual funds by retrieving information exclusively from official public sources such as AMC (Asset Management Company) websites, AMFI, and SEBI.

The system must not give investment advice, opinions, or recommendations. Every response must include a single, clear source link and follow defined constraints around clarity, accuracy, and compliance.

The problem this solves: retail investors and support teams need short, checkable answers about scheme facts (expense ratio, exit load, SIP minimums, lock-in, riskometer, benchmark, and similar) without crossing into advice or pulling from unofficial blogs and aggregators.

## Objective

Design and implement a lightweight Retrieval-Augmented Generation (RAG) assistant that:

1. Answers factual queries about mutual fund schemes.
2. Uses a curated corpus of official documents.
3. Provides concise, source-backed responses.

## Who it is for

- Retail investors comparing mutual fund schemes.
- Customer support and content teams handling repetitive mutual fund queries.

The unit of answer is a short factual statement about a scheme or process, tied to exactly one citation and a last-updated footer. The product does not recommend funds or compare performance.

## Scope of work

### 1. Corpus definition

Select one Asset Management Company (AMC). For this project, use the following Groww scheme URLs as the data sources (HDFC schemes across categories such as mid-cap, small-cap, large-cap, silver ETF FoF, and multi-cap):

| Scheme | URL |
| --- | --- |
| HDFC Mid Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |
| HDFC Small Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth |
| HDFC Large Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| HDFC Silver ETF FoF — Direct Growth | https://groww.in/mutual-funds/hdfc-silver-etf-fof-direct-growth |
| HDFC Multi Cap Fund — Direct Growth | https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth |

### 2. FAQ assistant requirements

The assistant must answer facts-only queries, such as:

- Expense ratio of a scheme
- Exit load details
- Minimum SIP amount
- ELSS lock-in period
- Riskometer classification
- Benchmark index
- Process to download statements or capital gains reports

Each response must:

- Be limited to a maximum of **3 sentences**
- Include **exactly one** citation link
- Include a footer: `Last updated from sources: <date>`

### 3. Refusal handling

The assistant must refuse non-factual or advisory queries, such as:

- “Should I invest in this fund?”
- “Which fund is better?”

Refusal responses should:

- Be polite and clearly worded
- Reinforce the facts-only limitation
- Provide a relevant educational link (for example, an AMFI or SEBI resource)

### 4. User interface (minimal)

The solution should include a simple interface with:

- A welcome message
- Three example questions
- A visible disclaimer: `Facts-only. No investment advice.`

## Constraints

### Data and sources

- Use only official public sources (AMC, AMFI, SEBI).
- Do not use third-party blogs or aggregator websites.

### Privacy and security

Do not collect, store, or process:

- PAN or Aadhaar numbers
- Account numbers
- OTPs
- Email addresses or phone numbers

### Content restrictions

- No investment advice or recommendations.
- No performance comparisons or return calculations.
- For performance-related queries, provide a link to the official factsheet only.

### Transparency

- Responses must be short, factual, and verifiable.
- Every answer must include a source link and last updated date.

## Expected deliverables

1. **README** covering:
   - Setup instructions
   - Selected AMC and schemes
   - Architecture overview (RAG approach)
   - Known limitations
2. **Disclaimer snippet:** `Facts-only. No investment advice.`

## Success criteria

- Accurate retrieval of factual mutual fund information
- Strict adherence to facts-only responses
- Consistent inclusion of valid source citations
- Proper refusal of advisory queries
- Clean, minimal, and user-friendly interface

## Summary

Build a trustworthy, transparent, and compliant mutual fund FAQ assistant that prioritizes accuracy over intelligence. Users should receive only verified, source-backed financial information, without advisory bias or speculative content.

## How to use this document

The test for a change is the objective above: a person asks a factual mutual fund question, and the system either returns a short, cited answer from the curated official corpus or refuses politely when the query is advisory. When corpus sources, response rules, refusal copy, or UI requirements get decided, edit them into this file so the project has one context.
