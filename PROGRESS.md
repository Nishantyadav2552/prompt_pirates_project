# Project Progress

## Current status

- Phase: Phase 0 — requirements and architecture
- Status: In progress; planning complete, source verification partially blocked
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
- [ ] Freeze the remaining Pydantic contracts and PostgreSQL schema/Psycopg pool.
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

## Blockers and risks

- [ ] Assessor guide not supplied.
- [x] Preprocessing architecture is available in `Architecture.md`; no separate source image was attached.
- [ ] HCLTech full PDF must be downloaded and parser-tested locally.
- [ ] Final R1 metric must be verified as definitionally comparable across all reports.
- [ ] Organizer must clarify conflicting 4:00 pm and 6:30 pm submission/code-freeze references.
- [ ] Existing tests expect `/items` endpoints absent from the placeholder `main.py`; resolve deliberately when Phase 1 replaces the prototype.

## Integration checkpoints

- [ ] Parsed artifact → chunking contract.
- [ ] Child corpus → PostgreSQL/Chroma/BM25 version match.
- [ ] PostgreSQL facts → cited R1 chart.
- [ ] Hybrid retrieval → grounded R2 response/refusal.
- [ ] LangGraph → FastAPI → Streamlit end-to-end.
- [ ] Three tested iteration commits plus final README/REPORT review.

