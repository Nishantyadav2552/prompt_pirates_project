# Annual Report Intelligence

Hackathon system for comparing TCS, Infosys, and HCLTech using annual reports as the only answer evidence. It provides a structured three-company financial comparison (R1) and grounded question answering with report/page citations and an exact `Not found in the reports.` refusal (R2).

## Current status

The complete preprocessing-to-UI contract is implemented and covered by offline tests. Only the TCS FY2025–26 report has been locally parser-tested; Infosys and HCLTech PDFs have not been supplied or ingested in this workspace. Therefore, the real three-company R1 chart and the final five report-backed R2 demo questions are not yet claimed as validated.

## Architecture

- PyMuPDF loading and fallback, with one shared cached Docling conversion.
- Evidence-preserving `ParsedDocument` JSON for text, tables, KPIs, charts and figures.
- Section → parent → child chunk hierarchy, including table-row and visual-evidence chunks.
- PostgreSQL as the authority; persistent Chroma and deterministic BM25 as derived child indexes.
- BGE-small dense search, BM25, RRF, optional cross-encoder reranking and parent expansion.
- Alias, semantic and optional structured-LLM metric mapping with deterministic `Decimal` normalization.
- Bounded LangGraph routing: PostgreSQL metrics first for numerical queries and hybrid RAG for qualitative or unresolved targets.
- FastAPI endpoints and a minimal Streamlit/Plotly demonstration UI.

No market data, news, websites or model world knowledge are accepted as answer evidence. Missing scale, currency, unit, scope or provenance is never silently invented.

## Source register

| Company | Report | Fiscal year | Official source | Local validation | Download/validation date |
|---|---|---:|---|---|---|
| TCS | Integrated Annual Report 2025–26 | FY2025–26 | [Official TCS PDF](https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/ar/annual-report-2025-2026.pdf) | Full 360-page PyMuPDF pass; selected Docling/table/visual pages | 2026-11-30 |
| Infosys | Integrated Annual Report 2025–26 | FY2025–26 | Official URL must be recorded when the PDF is supplied | Not locally available | Pending |
| HCLTech | Annual Report 2025–26 | FY2025–26 | Official URL must be recorded when the PDF is supplied | Not locally available | Pending |

Generated PDFs, parsed artifacts, indexes, embeddings and model caches are intentionally ignored by Git.

## Setup

Python 3.11+ and PostgreSQL are required. Use an isolated environment.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Configure environment variables in your shell or a local, uncommitted `.env`:

```text
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/financial_intelligence
DB_POOL_MIN_SIZE=1
DB_POOL_MAX_SIZE=5
DATA_DIR=data
ENABLE_DENSE_RETRIEVAL=false
ENABLE_CROSS_ENCODER=false
```

Dense retrieval is disabled by default so an uncached hackathon laptop does not download BGE weights during the first question. BM25 and RRF remain available. Set `ENABLE_DENSE_RETRIEVAL=true` only after caching `BAAI/bge-small-en-v1.5`; enable the cross-encoder separately after caching `cross-encoder/ms-marco-MiniLM-L-6-v2`.

Initialize PostgreSQL:

```powershell
python scripts/initialize_db.py
```

## Preprocess an annual report

The CLI accepts one-based physical page subsets for quick validation. Omit `--pages` for a complete report.

```powershell
python scripts/preprocess.py data/raw/tcs.pdf `
  --company tcs `
  --company-name "Tata Consultancy Services" `
  --report-title "Integrated Annual Report 2025-26" `
  --report-year FY2026 `
  --period-start 2025-04-01 `
  --period-end 2026-03-31 `
  --source-url "https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/ar/annual-report-2025-2026.pdf" `
  --pages 34 35
```

There is not yet a single production CLI that registers, chunks, indexes and extracts facts in one command. Those service modules are implemented and tested independently; populate PostgreSQL/Chroma/BM25 before expecting live API answers.

## Run the demonstration

Start the API and UI in separate terminals:

```powershell
uvicorn main:app --reload
streamlit run frontend/app.py
```

API endpoints:

- `GET /health`
- `GET /api/options`
- `POST /api/comparison` — structured R1 path; does not initialize an LLM or embedding model
- `POST /api/questions` — bounded LangGraph R2 path

The Streamlit UI handles loading, empty, partial, incompatible and backend-error states. It displays values, period, unit, scope, citations and supporting text/table/visual evidence metadata.

## Tests

```powershell
python -m pytest -q
python -m compileall -q src scripts frontend main.py
```

The Stage 8 audit added adversarial tests for cache invalidation, stale index cleanup, period filters, unverified tables, missing financial metadata, accounting signs, unsupported claims, citation failure, RAG fallback and multi-company calculations. The live PostgreSQL integration test is skipped unless `TEST_DATABASE_URL` is configured. No full-model download, GPU benchmark or unmeasured evaluation result is claimed.

## Failed attempts and constraints

- Full-report Docling conversion was too slow for the available CPU/time budget. Selected TCS page ranges were tested with real Docling, while the full 360-page check used PyMuPDF only.
- Large model smoke tests were intentionally skipped to avoid downloads and GPU requirements. Runtime has BM25/RRF and cross-encoder fallbacks.
- Live PostgreSQL integration could not run because `TEST_DATABASE_URL` was not configured.
- Early tests exposed stale PostgreSQL chunks, incomplete preprocessing cache keys, missing-period narrative filtering, unsafe scale inference and weak claim validation. Stage 8 added regressions and fixed these issues.
- Real cross-layout validation is blocked until official Infosys and HCLTech PDFs and source URLs are supplied.

## Team contributions

**Member 1:** Owned PDF registration, PyMuPDF/Docling preprocessing and source provenance. Built text, table, KPI and visual extraction with safe fallbacks. Supplied parsed contracts and representative TCS validation evidence.

**Member 2:** Owned hierarchical chunking, stable child identifiers and derived indexes. Implemented BGE/Chroma indexing and the aligned BM25 corpus. Added idempotency, stale-record cleanup and index-oriented tests.

**Member 3:** Owned dense/sparse retrieval, metadata filtering, RRF and cross-encoder reranking. Implemented parent expansion, evidence deduplication and multi-company balancing. Added graceful model-unavailable behavior and retrieval-quality tests.

**Member 4:** Owned shared schemas, PostgreSQL repositories, financial metrics and integration contracts. Implemented deterministic normalization/calculations and bounded LangGraph routing. Reviewed breaking interfaces, evidence validation and citation resolution.

**Member 5:** Owned FastAPI, Streamlit, Plotly and end-to-end demonstration behavior. Implemented R1/R2 views, loading/error/partial states and supporting-evidence displays. Added API/UI smoke tests and coordinated documentation/demo readiness.

## AI-assistant disclosure

AI coding assistants were used for planning, implementation suggestions, code review and test generation. Outputs were checked through Pydantic contracts, deterministic financial arithmetic, adversarial fixtures, provenance validation and the repository test suite. No AI-generated financial value is accepted without explicit annual-report evidence.
