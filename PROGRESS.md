# Project Progress

## Current status

- Phase: Phase 8 — testing and hardening
- Status: Complete for offline contracts; live three-report validation remains blocked
- Last updated: 2026-11-30
- Integration lead: Member 4

## Mandatory requirements

| Requirement | Status | Evidence needed |
|---|---|---|
| R1: cited three-company comparison chart | Interface complete; data pending | One verified, comparable FY2025–26 metric for TCS, Infosys, HCLTech |
| R2: grounded cited Q&A | Interface complete; demo evidence pending | Three answerable and two unanswerable verified demo questions |

## Iteration tracker

| Iteration | Outcome | Owner(s) | Status |
|---|---|---|---|
| 0 | Requirements, sources, contracts, architecture | Member 4 + team | In progress |
| 1 | R1 PostgreSQL-to-Plotly vertical slice | Members 1, 4, 5 | Not started |
| 2 | R2 hybrid-RAG/LangGraph vertical slice | Members 2, 3, 4, 5 | Not started |
| 3 | Full ingestion, validation, README/REPORT, demo | All | Not started |

## Member work

### Member 1 — ingestion

- [x] Implement generic PDF validation, stable hashing, registration metadata and caching.
- [x] Validate PyMuPDF page mapping and Docling text/table extraction on TCS samples.
- [x] Define the versioned `ParsedDocument` JSON contract and preprocessing interfaces.
- [x] Implement block classification and text/table/KPI/chart/figure/fallback processors.
- [x] Deliver generated test fixtures and validated JSON exports; remaining company fixtures are blocked on PDFs.

### Member 2 — chunks and indexes

- [x] Implement parent-child narrative, table-row and visual-evidence chunks.
- [x] Build lazy BGE-small embedding and persistent Chroma indexing over stable child IDs.
- [x] Add versioned BM25 over the identical child IDs in the retrieval phase.
- [ ] Reconcile PostgreSQL, Chroma, and BM25 corpus versions.

### Member 3 — retrieval

- [x] Implement filtered dense/BM25 retrieval, RRF, and cross-encoder reranking.
- [x] Implement parent lookup and per-company evidence coverage.
- [ ] Evaluate retrieval for the five demo questions.

### Member 4 — integration, data, orchestration

- [x] Freeze the preprocessing-side Pydantic/JSON contract; preserve downstream contract names.
- [x] Freeze the remaining shared contracts and PostgreSQL schema/Psycopg pool.
- [x] Implement verified metric lookup, comparability checks, and calculations.
- [x] Implement bounded LangGraph routing and grounded structured generation.

### Member 5 — API, UI, demo

- [x] Implement FastAPI contracts and Streamlit question/chart views.
- [x] Render Plotly values, fiscal year, unit, scope, and citations.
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
- [x] Completed the document preprocessing pipeline without starting chunking or retrieval.
- [x] Completed hierarchical chunking and PostgreSQL/BGE/Chroma indexing without starting retrieval.
- [x] Completed bounded hybrid retrieval without implementing answer generation or LangGraph.
- [x] Completed financial extraction, normalization, lookup and R1-ready comparison data without implementing UI or LangGraph.
- [x] Completed bounded two-pipeline LangGraph orchestration without implementing API or UI.
- [x] Completed functional FastAPI/Streamlit/Plotly integration for R1 and R2.
- [x] Completed three-stream Stage 8 audit, adversarial fixes and README handoff.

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
- `python -m pip check`: reports pre-existing shared-environment conflicts (`mlflow` expects older pandas/pyarrow); use an isolated project virtual environment. Preprocessing tests are unaffected.
- Non-blocking warning: installed FastAPI test client reports an upstream `httpx`/Starlette deprecation warning.

## Phase 2 preprocessing record

### Completed tasks

- [x] Added PyMuPDF PDF validation, SHA-256 IDs, page labels, one-based physical pages, bounding boxes and selective OCR fallback.
- [x] Added evidence-preserving text cleanup, repeated margin removal, generic heading detection and section hierarchy.
- [x] Added one shared Docling conversion adapter with in-process and disk caches; table/visual processors never reconvert the PDF.
- [x] Added structured Docling table mapping for explicit headers, rows, spans, captions, periods, units, scope, footnotes and cell provenance.
- [x] Added PyMuPDF/Pillow chart, figure, diagram and KPI-dashboard assets with checksums, visible labels, captions and nearby text.
- [x] Kept chart values empty unless explicitly present in visible text; uncertain visuals remain `unverified` or `metadata_only`.
- [x] Added recoverable fallbacks, Pydantic validation, atomic `ParsedDocument` v1.0 JSON export and optional PostgreSQL metadata persistence.
- [x] Added config-aware final JSON caching and project-local Docling model caching.
- [x] Added a CLI for full reports or selected one-based page subsets.

### Changed files

- Dependencies: `pyproject.toml`, `requirements.txt`, `.gitignore`.
- Pipeline: `src/preprocessing/`, `scripts/preprocess.py`.
- Tests: `tests/test_preprocessing_pymupdf.py`, `tests/test_preprocessing_tables.py`, `tests/test_preprocessing_visuals.py`, `tests/test_preprocessing_pipeline.py`.

### Actual validation results

- `python -m pytest -q`: **23 passed, 1 skipped, 0 failed** after the final cache-invalidation test; PostgreSQL integration remains the only environment skip.
- `python -m compileall -q src scripts`: passed.
- Full TCS FY2026 PyMuPDF-only pass: **360 pages**, **11,288 text blocks**, **1,569 heuristic sections**, **0 fallback pages**, **2 warnings**, completed in about **15 seconds**. Docling and visuals were intentionally disabled for this bounded full-report check.
- TCS physical PDF pages 34–35 with real Docling: **64 text blocks and 2 structured tables**; the financial table preserved five columns, 24 rows, FY2025/FY2026 header text and `crore` scale.
- TCS physical PDF pages 92–93 with real Docling: **48 text blocks and 1 structured table** with page/bounding-box provenance.
- TCS physical PDF pages 65–67 visual sample: **2 chart assets and 1 figure/diagram asset**; no numerical values were inferred from geometry.
- Repeated real Docling conversion used the ignored project-local model cache. Full-report Docling conversion was not run because it is too slow and download/CPU intensive for the available machine.

### Known limitations

- Only the locally available TCS report was exercised. Infosys and HCLTech require their local PDFs before cross-layout validation can be claimed.
- Generic heading heuristics can over-segment dense annual-report layouts; section hierarchy requires evaluation during downstream retrieval testing.
- Docling may preserve a malformed currency glyph as original evidence; currency remains unknown rather than being guessed when the symbol is not reliable.
- OCR needs an available OCR engine and was tested only through graceful selective fallback, not a large scanned report.
- Visual extraction preserves evidence and visible labels but does not perform advanced pixel-level chart interpretation.
- Live PostgreSQL persistence remains unverified because `TEST_DATABASE_URL` is not configured.
- GPU-heavy cross-encoder and other later-phase model checks were not run and are outside this phase.

## Phase 3 chunking, embedding and indexing record

### Completed tasks

- [x] Added section-level grouping, coherent text parents and recursive children with configurable 800–1200/250–350 token targets and 30–50 token overlap.
- [x] Added table parents containing the complete structured table and row-group children that repeat headers, periods, units, scope and footnotes.
- [x] Added searchable visual-caption/description chunks that retain asset IDs and paths; only explicitly verified chart labels enter searchable numeric text.
- [x] Preserved stable parent-child IDs, company, report year, physical/printed pages, sections, citations, row/column references and original evidence.
- [x] Added a unified `ParsedDocument` → `ChunkBundle` pipeline; PDFs are never reparsed.
- [x] Added idempotent PostgreSQL parent/child upserts and validated parent-before-child persistence.
- [x] Added lazy, batched, normalized `BAAI/bge-small-en-v1.5` embeddings and persistent Chroma upserts with scalar metadata and stale-document cleanup.
- [x] Added a unified indexing pipeline and dependency declarations for Sentence Transformers and ChromaDB.

### Changed files

- Chunking: `src/chunking/config.py`, `src/chunking/text.py`, `src/chunking/table_visual.py`, `src/chunking/pipeline.py`, `src/chunking/__init__.py`.
- Indexing: `src/indexing/models.py`, `src/indexing/embedder.py`, `src/indexing/chroma_store.py`, `src/indexing/persistence.py`, `src/indexing/pipeline.py`, `src/indexing/__init__.py`.
- Storage/dependencies: `src/database/repositories.py`, `pyproject.toml`, `requirements.txt`.
- Tests: `tests/test_text_chunking.py`, `tests/test_table_visual_chunking.py`, `tests/test_indexing.py`, `tests/test_stage3_pipeline.py`.

### Actual validation results

- Stage 3 focused suite: **13 passed, 0 failed**.
- Full `python -m pytest -q`: **36 passed, 1 skipped, 0 failed**.
- Skipped: live PostgreSQL integration because `TEST_DATABASE_URL` is not configured.
- No BGE weights were downloaded and no GPU was used. Embedding, Chroma and PostgreSQL orchestration were tested with deterministic fakes; production adapters remain lazy.
- No full-report reprocessing was performed because Stage 3 consumes the validated preprocessing JSON contract.

### Known limitations

- A real BGE model smoke test and persistent Chroma disk smoke test remain for a machine where model download/cache time is acceptable.
- Live PostgreSQL idempotency remains unverified until `TEST_DATABASE_URL` is configured.
- BM25, corpus-version reconciliation, retrieval, reranking and answer generation are later-phase work and were not implemented.

## Phase 4 hybrid retrieval record

### Completed tasks

- [x] Added Chroma dense retrieval using the long-lived Stage 3 BGE embedder with scalar metadata filters and cosine similarity scores.
- [x] Added deterministic, versioned BM25 over the same stable child chunk IDs.
- [x] Added company, report year, document, content type, reporting scope and financial-period filtering.
- [x] Added rank-only RRF with a configurable constant of 60 while preserving dense and sparse ranks/scores.
- [x] Added lazy, load-once `cross-encoder/ms-marco-MiniLM-L-6-v2` reranking for 15–20 fused candidates.
- [x] Added a graceful, observable RRF-only fallback when the cross-encoder cannot load or predict.
- [x] Added PostgreSQL-authoritative child reconstruction and bounded parent-context expansion after reranking.
- [x] Added overlapping-evidence deduplication, citation preservation and round-robin multi-company coverage.
- [x] Added structured `HybridRetrievalResult` output with evidence scores, child/parent IDs, citations, parent contexts and fallback status.

### Changed files

- Retrieval: `src/retrieval/config.py`, `src/retrieval/models.py`, `src/retrieval/sparse.py`, `src/retrieval/dense.py`, `src/retrieval/fusion.py`, `src/retrieval/reranker.py`, `src/retrieval/context.py`, `src/retrieval/pipeline.py`, `src/retrieval/__init__.py`.
- PostgreSQL lookup: `src/database/repositories.py`.
- Tests: `tests/test_sparse_retrieval.py`, `tests/test_dense_retrieval.py`, `tests/test_retrieval_ranking.py`, `tests/test_retrieval_pipeline.py`.

### Actual validation results

- Stage 4 focused suite: **15 passed, 0 failed**.
- Full `python -m pytest -q`: **51 passed, 1 skipped, 0 failed**.
- `python -m compileall -q src scripts`: passed.
- Skipped: live PostgreSQL integration because `TEST_DATABASE_URL` is not configured.
- Representative mocked financial and qualitative queries exercised ranking and filters across TCS, Infosys and HCLTech fixtures.
- No BGE or cross-encoder weights were downloaded and no GPU was used. Model and Chroma behavior was tested with deterministic fakes.

### Known limitations

- Real-model relevance quality has not been measured; a cached CPU/GPU model smoke test is deferred to a suitable machine.
- Live Chroma/PostgreSQL corpus reconciliation remains unverified without populated indexes and `TEST_DATABASE_URL`.
- The five final demo questions cannot be evaluated until all three annual reports are ingested and indexed.
- Metric extraction, LangGraph routing and final answer generation remain intentionally unimplemented.

## Phase 5 financial metric record

### Completed tasks

- [x] Added configuration-driven canonical definitions and aliases for common financial and operational metrics without limiting unfamiliar candidates.
- [x] Added candidate extraction from structured tables, KPI dashboards, narrative text, verified chart labels, figures and fallback text.
- [x] Added exact alias, cached semantic and bounded structured-LLM resolution; unknown or low-confidence labels remain unresolved.
- [x] Added deterministic `Decimal` parsing for signs, parentheses, currencies, percentages and crore/lakh/million/billion scales.
- [x] Normalized fiscal periods separately from publication metadata and preserved original values, labels, scope, adjustment basis and provenance.
- [x] Added deterministic verification rules; structured facts with explicit scope can be verified while ambiguous evidence remains candidate/rejected.
- [x] Added idempotent PostgreSQL storage for definitions, resolved facts and unresolved/rejected metric candidates with extraction/mapping methods.
- [x] Added parameterized multi-company, multi-metric, multi-period lookup with unresolved targets and programmatic citations.
- [x] Added comparison-ready R1 data with strict metric/period/scope/currency/unit/adjustment compatibility and per-company citations.
- [x] Added deterministic difference and percentage-change calculations with zero-denominator rejection.

### Changed files

- Metric configuration: `config/metric_definitions.json`.
- Financial pipeline: `src/financial/catalog.py`, `src/financial/models.py`, `src/financial/normalization.py`, `src/financial/extraction.py`, `src/financial/resolution.py`, `src/financial/pipeline.py`, `src/financial/lookup.py`, `src/financial/comparison.py`, `src/financial/__init__.py`.
- Shared/storage contract: `src/schemas/financial.py`, `src/database/repositories.py`, `sql/001_initial.sql`.
- Tests: `tests/test_financial_normalization.py`, `tests/test_financial_extraction.py`, `tests/test_metric_resolution.py`, `tests/test_metric_lookup_comparison.py`.

### Actual validation results

- Phase 5 focused financial suite: **12 passed, 0 failed**.
- Full `python -m pytest -q`: **63 passed, 1 skipped, 0 failed**.
- `python -m compileall -q src scripts`: passed.
- Skipped: live PostgreSQL integration because `TEST_DATABASE_URL` is not configured.
- Fixtures exercised TCS-, Infosys- and HCLTech-style evidence, INR crore/million conversion, percentages, negatives, citations, missing-company lookup and incompatible comparisons.
- Semantic and LLM resolution were tested with deterministic fakes; no model/API download, network call or GPU was used.

### Known limitations

- Actual three-report R1 facts still require local Infosys and HCLTech ingestion plus manual evidence/comparability validation.
- Narrative rules intentionally favor precision and may retain extra unresolved numeric candidates rather than guessing mappings.
- Real semantic-model and LLM-provider quality/cost have not been measured; both are optional and deterministic validation remains authoritative.
- Live PostgreSQL candidate/fact persistence remains unverified until `TEST_DATABASE_URL` is configured and the schema is initialized.
- LangGraph orchestration, final answer generation, FastAPI/UI and Plotly rendering remain intentionally unimplemented.

## Phase 6 LangGraph orchestration record

### Completed tasks

- [x] Added an acyclic LangGraph `StateGraph` with `TypedDict` state and Pydantic validation at request, planning, lookup, retrieval, generation and response boundaries.
- [x] Added deterministic query decomposition for company, fiscal period, canonical metric, scope, intent and requested calculation.
- [x] Routed numerical queries through the existing PostgreSQL metric lookup and qualitative queries directly through the existing hybrid retriever.
- [x] Sent only unresolved numerical company/metric/period targets to RAG; mixed queries merge structured facts and narrative evidence.
- [x] Added evidence/citation merging and deduplication without duplicating lookup, BM25, dense, RRF, reranking or parent-context logic.
- [x] Added deterministic `Decimal` calculations with compatibility and zero-denominator checks.
- [x] Added trusted Python citation resolution from document/chunk provenance; generation cannot invent report pages.
- [x] Added one-call structured generation plus a safe deterministic local generator, claim-to-evidence validation and unsupported-number rejection.
- [x] Added exact `Not found in the reports.` refusal, partial-answer reporting and separate `system_error` handling.
- [x] Kept the graph bounded: no agent loops, retries, autonomous subgraphs or repeated model calls.

### Changed files

- Dependencies: `pyproject.toml`, `requirements.txt` (`langgraph`).
- Orchestration: `src/orchestration/models.py`, `src/orchestration/state.py`, `src/orchestration/analysis.py`, `src/orchestration/citations.py`, `src/orchestration/generation.py`, `src/orchestration/graph.py`, `src/orchestration/__init__.py`.
- Tests: `tests/test_orchestration_graph.py`.

### Actual validation results

- Phase 6 orchestration suite: **6 passed, 0 failed**.
- Full `python -m pytest -q`: **69 passed, 1 skipped, 0 failed**.
- `python -m compileall -q src scripts`: passed.
- Skipped: live PostgreSQL integration because `TEST_DATABASE_URL` is not configured.
- Tests cover metric-only, RAG-only, unresolved-target fallback, mixed, deterministic-calculation, unanswerable and service-failure behavior.
- All generation, lookup and retrieval services used deterministic fakes/local adapters; no API calls, downloads or GPU work were performed.

### Known limitations

- The final five report-backed demo questions still require complete TCS, Infosys and HCLTech ingestion/indexing and measured evidence review.
- No external LLM provider is configured; `StructuredLLMGenerator` is an injected validated adapter and the local deterministic generator is the safe default.
- Live PostgreSQL/Chroma orchestration has not been exercised because populated indexes and `TEST_DATABASE_URL` are unavailable.
- FastAPI, Streamlit and Plotly remain intentionally outside this phase.

## Phase 7 API and UI integration record

### Completed tasks

- [x] Added FastAPI application factory and `/api/options`, `/api/comparison` and `/api/questions` endpoints while preserving root/health behavior.
- [x] Added an R1 comparison service that uses only PostgreSQL metric lookup and deterministic compatibility validation; it never initializes the R2 workflow or an LLM.
- [x] Added explicit `success`, `partial`, `empty` and `incompatible` comparison responses with missing-target details and citations.
- [x] Added lazy production wiring for PostgreSQL, BM25, Chroma/BGE, reranking, parent lookup and LangGraph; heavy R2 services initialize only on the first question.
- [x] Added R2 API output for answer status, trusted citations and supporting fact/text/table/visual evidence.
- [x] Added a minimal Streamlit interface with three-company/metric/period/scope selection, Plotly comparison chart, natural-language question box, loading indicators, citations, evidence expanders and backend error states.
- [x] Disabled cross-encoder loading by default for fast local demos while retaining the existing configurable reranker and RRF fallback.
- [x] Added API/UI smoke tests proving endpoints invoke injected backend services and do not use hardcoded demo answers.

### Run commands

- API: `uvicorn main:app --reload`
- UI: `streamlit run frontend/app.py`
- Optional UI backend override: set `API_BASE_URL` before starting Streamlit.

### Changed files

- API: `src/api/models.py`, `src/api/services.py`, `src/api/runtime.py`, `src/api/routes.py`, `src/api/app.py`, `src/api/__init__.py`, `main.py`.
- UI: `frontend/app.py`.
- Runtime/supporting evidence: `src/settings.py`, `src/database/repositories.py`, `src/orchestration/models.py`, `src/orchestration/graph.py`.
- Dependencies: `pyproject.toml`, `requirements.txt`.
- Tests: `tests/test_api_ui_integration.py`.

### Actual validation results

- API/UI integration plus existing root/health smoke suite: **6 passed, 0 failed**.
- Full `python -m pytest -q`: **73 passed, 1 skipped, 0 failed**.
- `python -m compileall -q src scripts frontend main.py`: passed.
- Skipped: live PostgreSQL integration because `TEST_DATABASE_URL` is not configured.
- One non-blocking Starlette deprecation warning is emitted by the installed FastAPI `TestClient`/`httpx` combination.
- No embedding/reranking downloads, external LLM calls or GPU tests were run.

### Known limitations

- The UI and endpoints are functionally tested with contract-compatible service fixtures; live PostgreSQL/Chroma end-to-end validation requires populated three-report data.
- R1 cannot display a real three-company chart until comparable verified facts for all three companies are loaded.
- R2's required three answerable and two unanswerable final demo questions still require complete report ingestion and evidence review.
- The Streamlit interface intentionally prioritizes speed and clarity over visual polish.

## Phase 8 testing and hardening record

### Parallel audit ownership

- Subagent 1 tested preprocessing, chunking, indexing and retrieval quality: **41 initial focused tests passed** before code review findings.
- Subagent 2 tested metric extraction, normalization, calculations and comparisons: **16 initial focused tests passed** before adversarial findings.
- Subagent 3 tested LangGraph, RAG fallback, citations, refusals and API workflows: **12 initial focused tests passed** before grounding findings.
- All subagents initially reported without editing production files. Independent fixes were delegated only after findings were consolidated.

### Bugs found and resolved

- [x] Fiscal-period filters no longer discard narrative chunks that lack block-level periods; report year is used only when explicit period metadata is absent.
- [x] PostgreSQL chunk rebuilds delete stale document-scoped parents/children, and empty rebuilds clear derived Chroma entries.
- [x] Preprocessing cache fingerprints now include Docling/OCR/visual/page options plus parser and contract versions.
- [x] Missing financial scale is no longer treated as base units and converted into a fabricated crore value.
- [x] Missing currency/unit/scale is not copied from canonical definitions and presented as report evidence.
- [x] Structurally unverified tables cannot produce `verified` financial facts.
- [x] Empty metric lookups produce unresolved targets even when company or period was omitted, preserving numerical-to-RAG fallback.
- [x] Explicit exceptional/one-time adjustment phrases are classified conservatively as adjusted or reported.
- [x] Claim validation now checks meaningful textual support, signed accounting values, currency/scale context and provenance excerpts.
- [x] Retrieval evidence without resolvable trusted citations is dropped without poisoning otherwise supported partial answers.
- [x] Ambiguous calculations over more than two company facts are refused instead of silently using the first two.
- [x] Production R2 defaults to BM25/RRF and can opt into dense retrieval with `ENABLE_DENSE_RETRIEVAL=true`; dense failures degrade safely.

### Documentation

- [x] Added `README.md` with architecture, setup/run commands, source register, API/UI operation, test commands, failed attempts, constraints, team contributions and AI-assistant disclosure.
- [x] Recorded that only TCS is locally validated and that Infosys/HCLTech source URLs and PDFs remain pending rather than claiming an unmeasured three-report demo.

### Final measured validation

- Full `python -m pytest -q`: **90 passed, 1 skipped, 0 failed**.
- `python -m compileall -q src scripts frontend main.py`: passed.
- `git diff --check`: passed.
- Skipped: live PostgreSQL integration because `TEST_DATABASE_URL` is not configured.
- Warning: one non-blocking Starlette/FastAPI `TestClient` deprecation warning from the installed `httpx` combination.
- No model downloads, external LLM calls, GPU tests or full-report Docling reruns were performed during Stage 8.

### Remaining validation gaps

- Complete official Infosys and HCLTech source registration, ingestion, chunk/index publication and manual citation review.
- Reconcile populated PostgreSQL/Chroma/BM25 IDs and run the live database integration test.
- Validate one actually comparable three-company R1 fact set and the required three answerable/two unanswerable R2 demo questions.
- Run cached BGE/cross-encoder relevance evaluation only on a suitable machine; BM25/RRF remains the offline-safe demo default.
- Create the required final `REPORT.md` and perform demo rehearsal in the later submission-hardening step.

## Blockers and risks

- [ ] Assessor guide not supplied.
- [x] Preprocessing architecture is available in `Architecture.md`; no separate source image was attached.
- [ ] HCLTech full PDF must be downloaded and parser-tested locally.
- [ ] Infosys and HCLTech PDFs must be supplied locally for preprocessing-layout validation.
- [ ] Final R1 metric must be verified as definitionally comparable across all reports.
- [ ] Organizer must clarify conflicting 4:00 pm and 6:30 pm submission/code-freeze references.
- [x] Resolved the placeholder `/items` test mismatch by removing unrelated expectations while preserving working root/health behavior.
- [ ] Configure `TEST_DATABASE_URL` and run the live PostgreSQL integration test before declaring database integration verified.

## Integration checkpoints

- [x] Parsed artifact → chunking contract.
- [ ] Child corpus → PostgreSQL/Chroma/BM25 version match (stable IDs implemented; live reconciliation pending).
- [ ] PostgreSQL facts → cited R1 chart (API/Plotly path complete; three verified live facts pending).
- [x] Hybrid retrieval → grounded R2 response/refusal contract (real three-report demo evidence pending).
- [x] LangGraph → FastAPI → Streamlit contract path (live populated-data smoke pending).
- [ ] Three tested iteration commits plus final README/REPORT review.

