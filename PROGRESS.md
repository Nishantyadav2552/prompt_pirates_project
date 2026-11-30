# Project Progress

## Current status

- Phase: Phase 1 — project foundation
- Status: Complete; unit-tested, live PostgreSQL integration pending environment
- Last updated: 2026-11-30
- Integration lead: Member 4

## Mandatory requirements

| Requirement | Status | Evidence needed |
|---|---|---|
| R1: cited three-company comparison chart | Not started | One verified, comparable FY2025–26 metric for TCS, Infosys, HCLTech |
| R2: grounded cited Q&A | Not started | Three answerable and two unanswerable verified demo questions |

## Iteration tracker

| Iteration | Outcome | Owner(s) | Status |
|---|---|---|---|
| 0 | Requirements, sources, contracts, architecture | Member 4 + team | In progress |
| 1 | R1 PostgreSQL-to-Plotly vertical slice | Members 1, 4, 5 | Not started |
| 2 | R2 hybrid-RAG/LangGraph vertical slice | Members 2, 3, 4, 5 | Not started |
| 3 | Full ingestion, validation, README/REPORT, demo | All | Not started |

## Member work

### Member 1 — ingestion

- [ ] Register and hash the three official FY2025–26 PDFs.
- [ ] Validate PyMuPDF page mapping and Docling text/table extraction.
- [x] Define the versioned `ParsedDocument` JSON contract and preprocessing interfaces.
- [ ] Implement block classification and text/table/KPI/chart/figure/fallback processors.
- [ ] Deliver cited parsed fixtures and JSON snapshots for the R1 metric and R2 questions.

### Member 2 — chunks and indexes

- [ ] Implement parent-child narrative and table-row chunks.
- [ ] Build BGE-small/Chroma and versioned BM25 over identical child IDs.
- [ ] Reconcile PostgreSQL, Chroma, and BM25 corpus versions.

### Member 3 — retrieval

- [ ] Implement filtered dense/BM25 retrieval, RRF, and cross-encoder reranking.
- [ ] Implement parent lookup and per-company evidence coverage.
- [ ] Evaluate retrieval for the five demo questions.

### Member 4 — integration, data, orchestration

- [x] Freeze the preprocessing-side Pydantic/JSON contract; preserve downstream contract names.
- [x] Freeze the remaining shared contracts and PostgreSQL schema/Psycopg pool.
- [ ] Implement verified metric lookup, comparability checks, and calculations.
- [ ] Implement bounded LangGraph routing and grounded LangChain generation.

### Member 5 — API, UI, demo

- [ ] Implement FastAPI contracts and Streamlit question/chart views.
- [ ] Render Plotly values, fiscal year, unit, scope, and citations.
- [ ] Own end-to-end tests, README, `REPORT.md`, and demo rehearsal.

## Completed

- [x] Inspected the official problem statement and existing placeholder repository.
- [x] Reviewed `Architecture.md` preprocessing, storage, retrieval, metric, citation, UI, and priority decisions.
- [x] Expanded document loading, Docling/PyMuPDF parsing, classification, processors, validation, export, fixtures, and acceptance criteria.
- [x] Resolved `ProcessedDocument`/`ParsedDocument` naming: one canonical `ParsedDocument` v1.0 contract.
- [x] Verified official FY2025–26 report sources for TCS, Infosys, and HCLTech.
- [x] Inspected TCS and Infosys report structure/content and identified comparability risks.
- [x] Defined the required PostgreSQL metric path and hybrid-RAG fallback under LangGraph.
- [x] Defined five-member boundaries and R1-first/R2-second MVP sequencing.
- [x] Completed Phase 1 settings, schemas, interfaces, PostgreSQL foundation, dependencies, and tests.

## Phase 1 implementation record

### Completed tasks

- [x] Added Python project/dependency configuration and safe `.env.example` values.
- [x] Added Pydantic Settings with validated PostgreSQL pool bounds and lazy cached loading.
- [x] Implemented shared document, provenance, content, table, visual, chunk, financial fact, citation, and retrieval schemas.
- [x] Preserved `ParsedDocument` v1.0 as canonical and `ProcessedDocument` as a compatibility alias.
- [x] Added future-module Protocol interfaces without implementing later phases.
- [x] Added lazy Psycopg 3 connection pooling with explicit open/close lifecycle.
- [x] Added idempotent PostgreSQL DDL, constraints, foreign keys, JSONB fields, and lookup indexes.
- [x] Added document, chunk, table, visual asset, metric-definition, and financial-fact repositories using parameterized SQL.
- [x] Added the database initialization entry point.
- [x] Preserved the existing root and health endpoints; removed unrelated placeholder item-route test expectations.

### Changed files

- Configuration: `pyproject.toml`, `requirements.txt`, `.env.example`, `.gitignore`.
- Shared foundation: `src/settings.py`, `src/interfaces.py`, `src/schemas/`.
- PostgreSQL foundation: `sql/001_initial.sql`, `src/database/`, `scripts/initialize_db.py`.
- Tests: `test_main.py`, `tests/test_settings.py`, `tests/test_schemas.py`, `tests/test_database_foundation.py`, `tests/test_database_integration.py`.

### Test results

- `pytest -q`: **12 passed, 1 skipped, 0 failed**.
- Skipped: live schema idempotency test because `TEST_DATABASE_URL` is not configured.
- `python -m compileall -q src scripts`: passed.
- Non-blocking warning: installed FastAPI test client reports an upstream `httpx`/Starlette deprecation warning.

## Blockers and risks

- [ ] Assessor guide not supplied.
- [x] Preprocessing architecture is available in `Architecture.md`; no separate source image was attached.
- [ ] HCLTech full PDF must be downloaded and parser-tested locally.
- [ ] Final R1 metric must be verified as definitionally comparable across all reports.
- [ ] Organizer must clarify conflicting 4:00 pm and 6:30 pm submission/code-freeze references.
- [x] Resolved the placeholder `/items` test mismatch by removing unrelated expectations while preserving working root/health behavior.
- [ ] Configure `TEST_DATABASE_URL` and run the live PostgreSQL integration test before declaring database integration verified.

## Integration checkpoints

- [ ] Parsed artifact → chunking contract.
- [ ] Child corpus → PostgreSQL/Chroma/BM25 version match.
- [ ] PostgreSQL facts → cited R1 chart.
- [ ] Hybrid retrieval → grounded R2 response/refusal.
- [ ] LangGraph → FastAPI → Streamlit end-to-end.
- [ ] Three tested iteration commits plus final README/REPORT review.

