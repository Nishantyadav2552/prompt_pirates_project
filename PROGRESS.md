# Project Progress

## Current Status

- Current phase: Phase 0 — Requirement Analysis and Planning
- Overall status: Planning; blocked on official source artifacts
- Last updated: 2026-11-30
- Integration lead: Member 4

The repository has been inspected and the initial architecture plan has been documented. Phase 0 is not complete because the official hackathon problem statement, assessor guide, and sample annual reports are not available in the repository.

## Phase Tracker

| Phase | Owner | Status | Dependencies | Planned tests/checks | Notes |
|---|---|---|---|---|---|
| 0. Requirements and planning | Member 4 + team | In progress / Blocked | Official guide and sample PDFs | Requirements trace, Markdown/Mermaid review | Planning artifacts created; official mapping remains unverified |
| 1. Foundation and contracts | Member 4; Member 5 assists | Not started | Phase 0 scope freeze | Schema, settings, migration, contract tests | Freeze contracts before parallel work |
| 2. Document parsing | Member 1 | Not started | Shared document schemas; sample PDFs | Parser, page provenance, table, cache tests | Can prototype on representative pages after sources arrive |
| 3. Chunking and indexing | Member 2 | Not started | Chunk contracts; mock or real parsed artifact | Boundary, table-row, ID, index reconciliation tests | Start with fixtures after Phase 1 |
| 4. Hybrid retrieval | Member 3 | Not started | Retrieval contracts; mock or real indexes | Dense, BM25, RRF, filters, target coverage | Evaluate independently of answer generation |
| 5. Financial analysis | Member 4 | Not started | Financial schemas; mock or real evidence | Decimal calculation and compatibility tests | Conservative metric aliases only |
| 6. Generation and orchestration | Member 4 | Not started | Query/response schemas; retrieval and finance contracts | Query classes, grounding, citation, failure tests | No unbounded workflow loops |
| 7. API and frontend | Member 5 | Not started | Stable API/response contract | Endpoint, rendering, UI smoke tests | Mock responses permit early UI work |
| 8. Evaluation and integration | Member 5 coordinates | Not started | Integrated P0 workflow and verified dataset | Full suite and measured evaluation | No invented metrics |
| 9. Final demonstration | Member 5; Member 4 signs off | Not started | Feature freeze and Phase 8 results | Clean-run rehearsal | Use real workflow and verified citations |

## Member Progress

### Member 1 — Document Ingestion

- [ ] Review the official source files and representative PDF pages.
- [ ] Implement document registration and duplicate hashing.
- [ ] Implement Docling parsing and PyMuPDF inspection/fallback.
- [ ] Preserve headings, paragraphs, tables, captions, and page provenance.
- [ ] Add selective OCR/scanned-page diagnostics and parsed-artifact caching.
- [ ] Deliver a validated `ParsedDocument` artifact to Member 2.

### Member 2 — Chunking, Embeddings, and Indexing

- [ ] Implement against shared mock parsed-document fixtures.
- [ ] Implement parent-child narrative chunking.
- [ ] Implement table-aware row/group chunks with repeated context.
- [ ] Store authoritative parents, children, and provenance.
- [ ] Implement CPU embedding batches and persistent Chroma indexing.
- [ ] Build/version BM25 from the same active child corpus.
- [ ] Validate idempotency and index count/checksum reconciliation.

### Member 3 — Retrieval

- [ ] Implement against mock indexed chunks.
- [ ] Implement dense search and eligible-set BM25 search.
- [ ] Implement metadata filtering, RRF, and deduplication.
- [ ] Implement bounded parent expansion and evidence coverage checks.
- [ ] Add configurable reranking only if evaluation supports it.
- [ ] Deliver retrieval results with stable IDs, ranks, and provenance.

### Member 4 — Financial Analysis, AI Orchestration, and Integration Lead

- [x] Own shared contracts, migrations, common settings, and integration decisions.
- [ ] Obtain/review official requirements and freeze MVP scope with the team.
- [ ] Implement conservative financial metric/fact contracts and storage.
- [ ] Implement unit/scope/period validation and Decimal calculations.
- [ ] Implement query understanding, decomposition, and bounded routing.
- [ ] Implement grounded generation, citation resolution, and response validation.
- [ ] Coordinate breaking schema, dependency, and migration changes.

### Member 5 — Backend, Frontend, Evaluation, and Demo

- [ ] Establish packaging/test automation with Member 4.
- [ ] Build the FastAPI query, health, and document-status endpoints.
- [ ] Build Streamlit chat, filters, comparison tables, citations, and errors.
- [ ] Connect the UI to the real orchestration service.
- [ ] Coordinate integration tests and the verified evaluation dataset.
- [ ] Prepare the reproducible final demonstration.

## Integration Checkpoints

- [ ] 1. Parser artifact validates against the chunker contract.
- [ ] 2. Stored/indexed corpus validates against the retrieval contract.
- [ ] 3. SQLite, Chroma, and BM25 corpus versions and IDs reconcile.
- [ ] 4. Retrieval and financial analysis produce a valid `AnswerResponse`.
- [ ] 5. API/UI renders real answers, citations, warnings, tables, and charts.
- [ ] 6. Clean full-report ingestion and end-to-end evaluation/demo pass.

## Completed Work

- [x] Inspected the repository, Git history, tracked files, dependencies, and current tests.
- [x] Confirmed that no official guide or annual-report PDFs are present.
- [x] Recorded the existing mismatch between `main.py` and item-route tests.
- [x] Reconciled the proposed architecture into a modular-monolith delivery plan.
- [x] Chosen Member 4 as integration lead and shared-contract owner.
- [x] Created initial Phase 0 planning, progress, and agent-guidance documents.

## Pending Work

- [ ] Add and review the official problem statement and assessor guide.
- [ ] Inspect the sample reports, including TCS 2025–26, across representative and difficult pages.
- [ ] Replace provisional requirement priorities with a verified assessor mapping.
- [ ] Confirm document licensing and permitted demo artifacts.
- [ ] Freeze P0 scope, shared schemas, public interfaces, and acceptance thresholds.
- [ ] Assign teammate names to numbered roles if the team wants named ownership.
- [ ] Begin Phase 1 only after Phase 0 approval.

## Blockers

1. The official hackathon problem statement is absent.
2. The official assessor guide and scoring criteria are absent.
3. The sample annual-report PDFs, including the referenced TCS 2025–26 report, are absent.
4. Report-specific parser/table risks and official P0 priorities therefore remain unverified.

These blockers do not prevent reviewing this architecture, but they prevent Phase 0 completion and a defensible scope freeze.

## Technical Decisions

- Use a modular monolith with independent offline ingestion and online query pipelines.
- Make SQLite authoritative for documents, chunks, parents, facts, and provenance.
- Treat ChromaDB and BM25 as versioned derived indexes over identical active child IDs.
- Use parent-child text chunks and structured table-row chunks under one child contract.
- Start with local BGE embeddings, hybrid retrieval, and RRF; reranking is optional.
- Use deterministic `Decimal` calculations and reject incompatible operands.
- Use a configurable LLM adapter and validate all structured output.
- Treat annual-report content as untrusted data and require evidence-linked claims.
- Keep ingestion CLI-first; UI upload remains P1 unless officially mandated.
- Do not start P2 features before P0 works end to end.

