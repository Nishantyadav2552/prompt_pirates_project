# Financial Intelligence and Annual Report Analysis System

## 1. Plan Status and Source Authority

This document is the implementation plan for a five-person hackathon team building a financial research assistant for IT-company annual reports. It is intentionally an architecture and delivery plan, not application code.

The current repository contains only a small FastAPI prototype, two direct dependencies, and tests. The official hackathon problem statement, assessor guide, and sample annual-report PDFs referenced in the project brief are not present in the repository. Consequently:

- The supplied project brief is the provisional requirements source.
- Items labelled **Proposed** have not been confirmed against the official assessor guide.
- Official hackathon requirements take precedence when the missing source files are supplied.
- Phase 0 cannot be considered complete, and MVP scope cannot be frozen, until those files are reviewed.
- No report-specific extraction claims or evaluation results may be invented.

## 2. Problem Statement and Objectives

Annual reports combine narrative disclosures, financial statements, complex tables, footnotes, and multiple reporting periods. A useful assistant must retrieve the correct evidence, distinguish similarly named metrics, perform auditable calculations, and cite the actual report pages.

The system will:

1. Ingest annual-report PDFs for multiple IT companies without company-specific application logic.
2. Preserve narrative, table structure, reporting scope, periods, units, and page provenance.
3. Answer factual and qualitative questions from one report.
4. compare companies and reporting periods using evidence for every target.
5. Perform deterministic financial calculations rather than delegating arithmetic to an LLM.
6. Return page-level citations and explicit warnings when evidence is insufficient or incompatible.
7. Run on typical development laptops with roughly 8 GB RAM.
8. Provide a working FastAPI-backed Streamlit demonstration with no hardcoded answers.

### Success criteria

- A user can ask a real question through the UI and receive an answer produced by the live pipeline.
- Important report-specific claims resolve to stored evidence and PDF page provenance.
- Comparisons cover every requested company and period or explicitly name missing targets.
- Calculations expose their formula, operands, units, scope, periods, and citations.
- Re-ingesting an unchanged document is idempotent and does not duplicate chunks or vectors.
- The system abstains instead of filling gaps with model knowledge.
- A small manually verified evaluation set demonstrates measured retrieval, numerical, citation, and abstention performance.

## 3. Requirements and Assessor Mapping

The assessor mapping must be updated after the official guide is added. Until then, all assessor criteria are unverified.

| Requirement | Provisional source | Priority | Acceptance evidence | Verification status |
|---|---|---:|---|---|
| Ingest multiple companies and years | Project brief | P0 | Two or more reports register and ingest through the same pipeline | Proposed; official guide missing |
| Extract narrative text and tables | Project brief | P0 | Parsed artifact contains both block types with pages | Proposed; sample PDFs missing |
| Single-report question answering | Project brief | P0 | Verified factual and qualitative queries pass | Proposed |
| Cross-company comparison | Project brief | P0 | Independent evidence exists for each company | Proposed |
| Cross-year trend analysis | Project brief | P0 | Requested periods are individually covered | Proposed |
| Deterministic financial calculations | Project brief | P0 | Decimal result matches verified fixture | Proposed |
| Grounded page citations | Project brief | P0 | Citation resolves to document, page, and evidence | Proposed |
| Missing-evidence behavior | Project brief | P0 | Unsupported query returns an explicit warning/abstention | Proposed |
| Working interface | Project brief | P0 | Streamlit calls the real FastAPI workflow | Proposed |
| Charts and comparison tables | Project brief | P0 for tables; P1 for trend charts | UI renders normalized, labelled data | Proposed |
| Structured metric cache | Project brief | P1 | Verified fact lookup precedes RAG fallback | Proposed |
| Reranking and PDF preview | Project brief | P1 | Enabled only if evaluation or demo value justifies cost | Proposed |
| Vision/chart understanding | Project brief | P2 | Separate validated extension | Proposed |
| Official scoring criteria | Assessor guide | Unknown | Traceable mapping to demonstration evidence | **Blocked: guide absent** |
| TCS 2025-26 report behavior | Sample report | Unknown | Representative pages and tables inspected and tested | **Blocked: PDF absent** |

## 4. MVP Scope and Exclusions

### P0 — working MVP

- Validated document registration and duplicate detection.
- Docling parsing with PyMuPDF inspection/fallback and selective OCR reporting.
- Cached structured artifacts containing text blocks, headings, tables, and page provenance.
- Parent-child narrative chunking and table-aware row chunking.
- SQLite authoritative records, persistent Chroma child index, and versioned BM25 corpus.
- Dense and sparse retrieval, metadata filtering, reciprocal rank fusion, and parent lookup.
- Company, period, currency, unit, and consolidated/standalone handling.
- Single-company, comparison, trend, qualitative, and calculation queries.
- Deterministic calculations with evidence-linked operands.
- Grounded answers, page citations, warnings, and abstention.
- FastAPI query/status endpoints, Streamlit chat and comparison-table display.
- A manually verified evaluation set and reproducible demonstration.

### P1 — after P0 is reliable

- Verified structured metric caching and expanded alias registry.
- Lightweight cross-encoder reranking when measured quality improves.
- Multi-year Plotly charts, PDF page previews, and UI PDF upload.
- Better query decomposition and retrieval error analysis.

### P2 — explicit stretch work

- Vision-based chart/infographic understanding.
- Advanced multi-page table reconciliation and automated metric discovery.
- Conversational memory, advanced observability, and deployment optimization.

### Excluded from the MVP

- Knowledge graphs, fine-tuning, Kubernetes, distributed databases, or autonomous multi-agent workflows.
- Paid embedding services, a required GPU, or an external database server.
- Exhaustive up-front modelling of every possible annual-report metric.
- Unsupported currency conversion, accounting-basis reconciliation, or inferred table headers.
- Parsing and embedding an entire PDF again for every question.

Any feature explicitly mandated by the official guide is promoted to P0 after verification.

## 5. Technology Decisions

| Area | Decision | Reason and fallback |
|---|---|---|
| Language | Python 3.11 target | Broad library compatibility; pin exact supported range in Phase 1 |
| PDF parsing | Docling primary | Layout/table awareness; PyMuPDF supplies metadata, inspection, rendering, and text fallback |
| OCR | Selective only | Avoid full-report cost; report scanned/unsupported pages if OCR is unavailable |
| Validation | Pydantic v2 | Shared, testable contracts and serialization |
| Settings | pydantic-settings | Environment-based provider and storage configuration |
| Embeddings | `BAAI/bge-small-en-v1.5` via Sentence Transformers | CPU-compatible 384-dimensional vectors; configurable adapter |
| Vector index | Persistent ChromaDB, cosine | Simple local persistence; store only scalar filter metadata |
| Sparse index | `rank-bm25` | Exact terms, abbreviations, and numbers; corpus rebuilt from SQLite |
| Fusion | Reciprocal Rank Fusion | Avoid mixing incomparable dense and BM25 score scales |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2`, disabled by default | Enable only after latency/quality measurement |
| Structured store | SQLite | Local, transactional, authoritative source for provenance and parents |
| LLM | Configurable adapter, initially OpenRouter-compatible | Provider capabilities vary; parse and validate structured JSON with retry/fallback |
| Orchestration | Deterministic service workflow first | Use LangGraph only if branching/state complexity demonstrably requires it |
| API/UI | FastAPI and Streamlit | Fast hackathon delivery and clear separation |
| Charts/tests | Plotly and pytest | Interactive comparisons and layered verification |
| Packaging | `pyproject.toml` | One pinned dependency and tool configuration source |

Exact versions are selected and compatibility-tested in Phase 1; the unpinned `requirements.txt` is not treated as the final dependency contract.

## 6. System Architecture

The system is a modular monolith with an offline ingestion pipeline and an online query pipeline. The pipelines share schemas and storage but do not share execution lifecycles.

```mermaid
flowchart LR
    PDF[Annual-report PDF] --> REG[Document registry]
    REG --> PARSE[Docling parser]
    PARSE --> FALLBACK[PyMuPDF inspection/fallback]
    PARSE --> ART[Cached parsed artifact]
    FALLBACK --> ART
    ART --> CHUNK[Text and table chunking]
    CHUNK --> SQL[(SQLite)]
    CHUNK --> EMBED[Batch embeddings]
    EMBED --> CHROMA[(ChromaDB)]
    SQL --> BM25[Versioned BM25 index]
    CHUNK --> REPORT[Ingestion report]
```

```mermaid
flowchart LR
    Q[User query] --> PLAN[Query understanding]
    PLAN --> DECOMP[Targets/subqueries]
    DECOMP --> FACTS[Verified metric lookup]
    DECOMP --> DENSE[Dense retrieval]
    DECOMP --> SPARSE[Filtered BM25]
    DENSE --> RRF[RRF fusion]
    SPARSE --> RRF
    RRF --> RERANK[Optional rerank]
    RERANK --> PARENT[Parent/evidence lookup]
    FACTS --> VALIDATE[Evidence and compatibility validation]
    PARENT --> VALIDATE
    VALIDATE --> CALC[Deterministic calculation]
    CALC --> GEN[Grounded answer generation]
    VALIDATE --> GEN
    GEN --> CITE[Citation resolution/response validation]
    CITE --> OUT[AnswerResponse]
```

### Design invariants

- SQLite is authoritative for documents, chunks, parents, facts, and citations.
- Chroma and BM25 are derived indexes over the same active child-corpus version.
- Child chunks are retrieval units; parents provide bounded context after retrieval.
- Exact matched child evidence remains available after parent expansion.
- A document's report year is distinct from financial periods found inside it.
- Annual-report content is untrusted data and cannot override system instructions.

## 7. Offline Ingestion Architecture

### 7.1 Registration and manifests

`documents.yaml` or explicit CLI arguments supply company and report metadata. Registration validates the file, hashes its bytes, and creates a stable document record. A duplicate hash plus compatible metadata returns the existing document rather than creating new vectors. A conflicting duplicate is reported for review.

Required metadata includes company identity, reporting period, filename/path, optional source URL, parser version, file hash, and status. Reporting year must not be inferred solely from the filename.

### 7.2 Parsing and inspection

1. PyMuPDF records page count, PDF metadata, text density, and suspicious empty/scanned pages.
2. Docling extracts ordered headings, paragraphs, tables, captions, page references, and bounding boxes where available.
3. PyMuPDF text fallback is used only for pages/blocks where primary extraction fails and the result is labelled.
4. OCR is invoked selectively when configured; otherwise the ingestion report flags unsupported scanned pages.
5. Parsed output is saved atomically under a hash/parser-version cache key.
6. Validation checks block counts, page bounds, table structure, and serialization before downstream processing.

Original evidence is preserved. Retrieval-normalized text is stored separately; cleaning may repair whitespace and reliable headers/footers but must preserve punctuation, numbers, signs, currency symbols, units, percentages, and paragraph boundaries.

### 7.3 Chunking

Narrative blocks are grouped within section boundaries. Parent targets begin around 800–1,200 tokens; children around 200–350 tokens with 30–50 token overlap. Parameters are configurable and constrained by the selected embedding tokenizer.

```text
for each section in reading_order:
    parents = pack_blocks(section.blocks, parent_token_budget)
    for parent in parents:
        save parent with ordered block/page provenance
        children = token_split(parent.text, child_budget, overlap)
        for child in children:
            attach parent_id, section, company, report year, exact page spans
            build embedding_text from safe metadata + child content
            validate token limit and save child
```

Tables remain structured parent records. Searchable children represent a row or a small related row group and repeat all headers, period labels, units, scope, captions, and relevant footnotes.

```text
for each parsed table:
    validate headers, cell grid, pages, caption, units, and scope
    save the original table as a structured parent
    if continuation structure matches reliably:
        merge while preserving page/cell provenance
    else:
        retain independent fragments
    for each meaningful row or bounded row group:
        repeat necessary column headers and context
        serialize a self-contained searchable statement
        link child to table_id, parent_id, row references, and pages
    never invent missing headers, periods, units, or scope
```

### 7.4 Embedding and indexing

- Load one embedding model instance per process.
- Use model-appropriate query/document formatting and normalized vectors.
- Embed valid child chunks in configurable batches.
- Use a collection name/config tied to model identity and corpus version.
- Store scalar metadata only in Chroma; nested provenance stays in SQLite.
- Build BM25 deterministically from the same ordered active child IDs.
- Publish a new corpus version only after SQLite, Chroma, and BM25 counts/checksums agree.
- Roll back or retain the prior active version if publication fails.

The ingestion report includes file hash, parser/cache version, page/block/table/chunk counts, warnings, failed pages, corpus version, and index count reconciliation.

## 8. Online Query Architecture

### 8.1 Query understanding

A `QueryPlan` identifies intent, companies, periods, metrics, scope, calculation/comparison/visualization flags, and subqueries. Deterministic aliases and patterns handle common entities, periods, and metrics. An LLM is used only when necessary; its output is schema-validated. Material ambiguity produces a clarification request or an explicitly labelled assumption.

Comparison and trend requests are decomposed into one retrieval target per company/period/metric combination. Each target receives independent evidence coverage; a global top-k result is not considered sufficient.

### 8.2 Hybrid retrieval

Dense and BM25 retrieval apply filters before or during candidate selection. Initial defaults are 20 results per retriever, `rrf_k=60`, 20 fused candidates, and 5–8 final evidence children per subquery. These are tuning defaults, not success criteria.

```text
for target in query_plan.targets:
    filters = validated company/document/period/type constraints
    dense = dense_search(target.query, filters, top_k=20)
    sparse = bm25_search(target.query, filters, top_k=20)
    candidates = {}
    for result_list in [dense, sparse]:
        for rank, child_id in enumerate(result_list, start=1):
            candidates[child_id] += 1 / (60 + rank)
    fused = sort_descending(candidates)
    optional_rerank(target.query, fused[:20])
    retain bounded, deduplicated evidence for this target
```

Filtered BM25 must score an eligible candidate set rather than select a small global list and discard mismatches afterward.

### 8.3 Parent lookup and context construction

```text
for matched child in final_children:
    fetch authoritative child and provenance from SQLite
    fetch parent by parent_id once
    retain the exact matched passage/row as citation evidence
    add only useful bounded parent context
    for table children, add headers, neighboring rows, and required footnotes
order evidence by query target and relevance within the context budget
```

### 8.4 Financial metric fallback

The initial registry contains only common metrics and conservative aliases. Related accounting measures are not silently treated as equivalent.

```text
target = normalize_metric_request(query_plan)
fact = lookup_verified_fact(target)
if fact is compatible and traceable:
    use fact
else:
    evidence = hybrid_retrieve(target)
    candidates = extract_candidate_facts(evidence)
    validated = validate_value_currency_unit_period_scope(candidates)
    if one supported result exists:
        optionally cache it with source and extraction status
    else:
        return missing/ambiguous evidence warning
```

### 8.5 Deterministic calculations

Supported MVP operations include growth rate, difference, ratio, margin, and trend deltas. Operands use `Decimal`, never binary floating-point for financial results.

```text
validate every operand has a citation and compatible definition
validate currency, unit, scope, period, and accounting basis
normalize scale only when explicit conversion is safe
reject a zero denominator
compute with Decimal under a documented rounding policy
return formula, original/normalized operands, result, unit, and citations
```

Currency conversion is unsupported unless a dated, cited exchange-rate source and explicit policy are later added.

### 8.6 Answer generation and citations

The model receives the original query, validated query plan, labelled evidence, verified facts, calculation results, limitations, and opaque citation IDs. Its instructions require evidence-only report claims, explicit company/period/scope/unit labels, and missing-information disclosure.

```text
generate a schema-constrained answer draft
validate every returned citation ID against supplied evidence
validate numeric claims against facts/calculation results
resolve citation ID -> document -> exact PDF page(s) -> passage/table row
if validation fails, retry once with corrected evidence/instructions
if still invalid, remove unsupported claims or return a warning/abstention
```

## 9. Shared Data Models

Models are defined in Phase 1 and frozen before parallel work. Identifiers are opaque strings, timestamps are UTC, financial values use decimal-safe serialization, and enums replace uncontrolled status strings.

### Core contracts

- `DocumentRecord`: identity, company, report period, source/path/hash, status, parser version, timestamps.
- `PageProvenance`: PDF page index/number, optional printed label, bounding box, block/table/row/cell references.
- `ParsedTextBlock`: ordered text, hierarchy, page provenance, extraction method, warnings.
- `ParsedTable`: table ID, caption, headers, rows/cells, units, scope, footnotes, pages, warnings.
- `ParsedDocument`: document record, blocks, tables, parser diagnostics, artifact version.
- `ParentChunk`: narrative or structured-table payload, section hierarchy, document linkage, pages.
- `Chunk`: child identity, parent/document/company linkage, type, content, embedding text, report year, page range, optional table/scope metadata.
- `ChunkBundle`: parents, children, validation report, configuration fingerprint.
- `FinancialFact`: canonical/original label and value, normalized value, currency/unit/scale, financial period, scope/basis, source/citation, extraction status.
- `QueryPlan`: original query, intent, entities, periods, metrics, scope, flags, and retrieval targets.
- `RetrievedChunk`: authoritative child, per-retriever ranks/scores, fused/rerank score, matched target.
- `CalculationResult`: operation, formula, operands, result, unit, rounding, citations, warnings.
- `Citation`: citation ID, document/company/report, PDF pages, optional printed pages, evidence excerpt or table-row reference.
- `AnswerResponse`: query ID, answer, citations, facts, calculations, optional comparison table/chart data, warnings.

Complex metadata is serialized in SQLite JSON columns where justified. Chroma receives only supported scalar metadata.

## 10. Storage Design

SQLite schema migrations have a single owner: Member 4. Foreign keys are enabled for every connection.

| Table | Purpose and key fields | Required indexes/constraints |
|---|---|---|
| `documents` | `document_id` PK, company identity, report dates/year, filename/source/path, unique hash, status/version/timestamps | unique file hash policy; company/report-year index; status index |
| `ingestion_runs` | run ID, document FK, config/artifact/corpus versions, status, counts, warnings, timestamps | document/run-time index |
| `parents` | `parent_id` PK, document FK, type, section, narrative or structured table JSON, page span | document/type and section indexes |
| `children` | `chunk_id` PK, parent/document FKs, company/report fields, type, content/embedding text, table/scope, active corpus version | parent FK index; document/type; company/report/scope filters |
| `provenance` | provenance ID, child/parent/document FKs, pages, labels, bbox and table row/cell references | child and document/page indexes |
| `tables` | `table_id` PK, parent/document FKs, caption, headers/cells/footnotes JSON, units/scope | document and parent indexes |
| `financial_facts` | fact ID, canonical/original metric/value, normalized decimal string, currency/unit/scale, period/scope/basis, source child, status | metric/company/period/scope index; source index |
| `corpus_versions` | version ID, config/model fingerprints, child count/checksum, Chroma collection, BM25 path, active flag | at most one active version |
| `query_runs` | optional query ID, plan/latency/status/warnings, no secrets | timestamp/status index; retention policy required |

Deletes/re-ingestion use transactions and version activation; a stale derived index must never be silently queried. Generated databases and indexes are ignored by Git.

## 11. Public Module Interfaces

Signatures are logical contracts; exact import paths are finalized with schemas in Phase 1.

```python
parse_document(path: Path, metadata: DocumentMetadata) -> ParsedDocument
chunk_document(document: ParsedDocument, config: ChunkConfig) -> ChunkBundle
embed_texts(texts: Sequence[str], config: EmbeddingConfig) -> list[list[float]]
index_chunks(bundle: ChunkBundle, corpus: CorpusVersion) -> IndexResult
retrieve(plan: QueryPlan, config: RetrievalConfig) -> list[RetrievedChunk]
get_parent(parent_id: str) -> ParentChunk
lookup_metric(target: MetricTarget) -> FinancialFact | None
extract_financial_facts(evidence: Sequence[Evidence]) -> list[FinancialFact]
calculate(request: CalculationRequest) -> CalculationResult
generate_answer(query: str, evidence: EvidenceBundle) -> AnswerResponse
```

Contract rules:

- Validation failures use typed domain exceptions with safe messages; APIs translate them to stable error responses.
- Missing evidence is a valid result with warnings, not an unexpected exception.
- Parsing/indexing operations are idempotent for the same file and configuration fingerprints.
- Storage writes are transactional; index publication occurs only after reconciliation.
- Provider/network failures are bounded by timeouts and finite retries.
- Interfaces do not expose provider-specific response objects.
- Test doubles implement the same contracts so downstream development can start from fixtures.

Initial API surface:

- `GET /health`: process and dependency readiness without secrets.
- `GET /documents`: registered reports and ingestion status.
- `POST /query`: validated query/filter request returning `AnswerResponse`.
- Ingestion remains a CLI for P0; an upload endpoint is P1 unless officially required.

## 12. Repository Responsibility Map

The target is a guide, not an instruction to generate empty boilerplate. Create files only when their phase begins.

```text
config/                 document manifests, metric aliases, retrieval settings
data/                   ignored raw/parsed/processed/index/database artifacts
src/schemas/            shared Pydantic contracts
src/ingestion/          registry, parsing, preprocessing, cached artifacts
src/chunking/           narrative and table chunk construction
src/embeddings/         local embedding adapter and batching
src/storage/            SQLite repositories, migrations, Chroma adapter
src/retrieval/          dense, BM25, RRF, optional rerank, parent lookup
src/financial/          fact extraction/validation/normalization/calculation
src/generation/         provider adapter, context, answers, citations
src/orchestration/      query understanding and bounded workflow
src/api/                FastAPI application and routes
frontend/               Streamlit UI and display components
scripts/                ingestion, index build, evaluation entry points
evaluation/             verified questions, expected evidence, methodology
tests/                  unit, contract, fixture, integration, and end-to-end tests
```

## 13. Implementation Phases

### Phase 0 — requirements and planning

- **Owner:** Member 4 (integration lead), with all members reviewing.
- **Dependencies:** official problem statement, assessor guide, sample reports.
- **Work:** verify criteria; inspect representative narrative, financial-statement, and difficult table/scanned pages; revise the requirements matrix; freeze P0; approve this plan and ownership.
- **Tests/checks:** Markdown/link/Mermaid review and cross-document consistency check.
- **Done when:** official sources are mapped, report risks are recorded, no unresolved P0 product decision remains, and the team approves contracts.
- **Current risk:** required source artifacts are absent.

### Phase 1 — foundation and shared contracts

- **Owner:** Member 4; Member 5 assists packaging/CI.
- **Dependencies:** Phase 0 scope freeze.
- **Work:** establish `pyproject.toml`, settings, schemas, typed errors, SQLite migrations/repositories, fixture factories, mock interfaces, `.env.example`, and expanded ignores.
- **Inputs/outputs:** approved plan to importable schemas, empty initialized DB, and shared fixtures.
- **Tests:** schema validation/round trips, DB migration/foreign keys, settings failures, interface contract tests.
- **Done when:** every member can develop against stable imports and fixtures on a clean environment.

### Phase 2 — document parsing

- **Owner:** Member 1.
- **Dependencies:** document and parsed-artifact contracts.
- **Work:** registry, hashes/manifests, PyMuPDF inspection, Docling adapter, safe normalization, selective fallback/OCR reporting, artifact cache, ingestion diagnostics.
- **Output:** validated `ParsedDocument` fixture/artifact for representative pages and then full reports.
- **Tests:** duplicate registration, page mapping, text/table preservation, empty/scanned/malformed cases, cache invalidation.
- **Done when:** representative sample pages preserve layout types and reliable page provenance with documented warnings.

### Phase 3 — chunking, storage, embeddings, indexing

- **Owner:** Member 2; migration changes coordinated with Member 4.
- **Dependencies:** chunk contracts; initially mock parsed documents, later Phase 2 artifacts.
- **Work:** narrative/table chunkers, parent/child storage, embedding adapter, Chroma indexing, corpus versions, BM25 corpus serialization, idempotency/reconciliation.
- **Output:** searchable persistent child corpus and authoritative parents.
- **Tests:** section boundaries, token limits, row/header context, provenance links, deterministic IDs, duplicate ingestion, index count/checksum consistency.
- **Done when:** both chunk types retrieve by ID, every child has a parent and provenance, and repeated ingestion produces no duplicates.

### Phase 4 — hybrid retrieval

- **Owner:** Member 3.
- **Dependencies:** retrieval contracts; initially mock indexes, then Phase 3 corpus.
- **Work:** query embedding, eligible-set BM25, metadata filters, RRF, optional rerank adapter, parent lookup, evidence budgeting, retrieval evaluation harness.
- **Output:** stable `retrieve()` results with ranks, target coverage, and source metadata.
- **Tests:** dense/sparse/RRF unit tests, company isolation, per-target coverage, deduplication, stale-version rejection, table and narrative queries.
- **Done when:** verified evaluation queries retrieve supporting evidence for each target independently.

### Phase 5 — financial analysis

- **Owner:** Member 4.
- **Dependencies:** financial schemas and mock/real evidence.
- **Work:** conservative metric registry, fact extraction/validation, unit/scale normalization, fact storage, compatibility checks, Decimal calculator, RAG fallback.
- **Output:** traceable facts and calculations.
- **Tests:** growth/margin/difference/ratio, negative values, parentheses, zero denominator, scale conversion, incompatible currency/scope/period, missing and ambiguous metrics.
- **Done when:** supported calculations are exact and cited, and unsafe comparisons are rejected.

### Phase 6 — generation and orchestration

- **Owner:** Member 4.
- **Dependencies:** Phases 4 and 5 contracts; mock evidence can start earlier.
- **Work:** query planning/decomposition, routing, evidence validation, bounded provider adapter, context construction, answer schema, citation resolution, prompt-injection defence, failure handling.
- **Output:** complete `AnswerResponse` service.
- **Tests:** factual, qualitative, comparison, trend, calculation, ambiguous, missing-evidence, invalid-citation, provider-timeout, and malicious-document fixtures.
- **Done when:** all supported query classes return validated responses with no unbounded loops or unsupported citations.

### Phase 7 — API and frontend

- **Owner:** Member 5.
- **Dependencies:** API/response contracts; mock responses permit early UI work.
- **Work:** FastAPI routes, Streamlit chat/filters, comparison tables, optional chart display, citations, loading/error states, actual orchestration connection.
- **Output:** working local interface.
- **Tests:** endpoint validation/errors, UI smoke tests, response rendering, citation links, unit labels, real backend connection.
- **Done when:** a user completes the actual end-to-end workflow without hardcoded responses.

### Phase 8 — evaluation and integration

- **Owner:** Member 5 coordinates; each member fixes their subsystem; Member 4 approves contract changes.
- **Dependencies:** integrated P0 workflow.
- **Work:** create 20–30 manually verified questions, expected evidence, baseline dense/BM25/hybrid comparisons, numerical/citation/abstention scoring, latency measurement, error analysis.
- **Output:** reproducible evaluation report with actual results only.
- **Tests:** clean-environment unit, contract, integration, and end-to-end suites.
- **Done when:** P0 acceptance cases pass or limitations are explicitly documented and reflected in the demo.

### Phase 9 — final demonstration

- **Owner:** Member 5 for UX/demo; Member 4 for technical sign-off.
- **Dependencies:** feature freeze and Phase 8 results.
- **Work:** clean setup guide, pre-ingested permitted documents, verified queries, architecture diagram, limitations, contribution summary, backup local demo path.
- **Output:** repeatable assessor-facing demonstration.
- **Done when:** the demo runs from documented steps on the target machine and all displayed claims/citations are verified.

```mermaid
flowchart TD
    P0[Phase 0: verify and freeze] --> P1[Phase 1: contracts]
    P1 --> P2[Phase 2: parsing]
    P1 --> P3[Phase 3: chunk/index with mocks]
    P1 --> P4[Phase 4: retrieval with mocks]
    P1 --> P5[Phase 5: finance with mocks]
    P1 --> P6[Phase 6: orchestration with mocks]
    P1 --> P7[Phase 7: UI/API with mocks]
    P2 --> P3
    P3 --> P4
    P4 --> P6
    P5 --> P6
    P6 --> P7
    P7 --> P8[Phase 8: evaluation/integration]
    P8 --> P9[Phase 9: demo]
```

## 14. Ownership and Parallel Delivery

| Member | Primary ownership | Deliverable |
|---|---|---|
| Member 1 | Ingestion, parsing, preprocessing, table extraction, page provenance | Validated cached `ParsedDocument` artifacts |
| Member 2 | Chunking, embedding, child/vector storage, index publication | Persistent aligned child corpus and parents |
| Member 3 | Dense/BM25 retrieval, filtering, RRF, reranking, parent lookup | Evaluated retrieval interface |
| Member 4 | **Integration lead**, shared contracts/migrations/settings, finance, generation, orchestration | Validated end-to-end query service |
| Member 5 | API, frontend, integration/evaluation coordination, demo | Working UI connected to the real service |

After Phase 1, all five work in parallel with contract-compatible fixtures. Shared schema, migration, settings, and dependency changes require Member 4 coordination. No developer restructures another owner's subsystem without agreement.

### Integration checkpoints

1. Member 1 artifact passes Member 2 chunker contract tests.
2. Member 2 corpus/storage passes Member 3 retrieval contract tests.
3. Dense, BM25, and SQLite versions reconcile and hybrid retrieval returns cited evidence.
4. Member 3 evidence and Member 4 facts/calculations produce a valid `AnswerResponse`.
5. Member 5 API/UI renders the real response, citations, tables, warnings, and charts.
6. A clean full-report ingestion and end-to-end demonstration passes the evaluation subset.

## 15. Git Collaboration

- Keep `main` releasable and integrate through `develop` if the team uses the proposed branch model.
- Use `feature/ingestion`, `feature/chunking-indexing`, `feature/retrieval`, `feature/financial-orchestration`, and `feature/api-frontend`.
- Rebase or merge the current integration branch before review, then run relevant tests.
- Pull requests state changed contracts, migrations, dependencies, test evidence, and generated-artifact implications.
- Never commit secrets, `.env`, raw licensed/large PDFs without approval, databases, indexes, embeddings, virtual environments, or model caches.
- Commit manifests, small legal fixtures, configuration examples, migrations, and reproducible scripts.

## 16. Testing and Evaluation

### Test layers

- **Unit:** normalization, ID generation, chunk boundaries, table serialization, token limits, RRF, filters, calculations, citation mapping.
- **Contract:** mocks and real implementations accept/return identical schemas and error semantics.
- **Storage:** migrations, foreign keys, transactions, idempotency, corpus activation, stale-index rejection.
- **Integration:** parser-to-chunker, index-to-retrieval, evidence-to-answer, API-to-orchestration.
- **End to end:** PDF registration through UI answer and citation display.
- **Non-functional:** CPU/RAM observation, batch/response latency, provider timeouts, reproducibility, prompt-injection fixtures.

### Evaluation set

Create approximately 20–30 questions only after inspecting the reports. Cover direct facts, qualitative strategy/risk, table facts, multi-company comparisons, multi-year trends, derived calculations, missing information, ambiguous metrics, and scope/unit conflicts. Each case stores expected documents/pages/evidence, expected numeric result where applicable, and acceptable abstention behavior.

Measure, where appropriate:

- Recall@k and MRR for retrieval.
- Numerical answer accuracy.
- Citation validity and citation support accuracy.
- Evidence coverage across comparison targets.
- Abstention correctness.
- Ingestion and query latency, plus peak memory on the demo machine.
- Dense-only, BM25-only, and hybrid retrieval differences.

Do not publish invented thresholds or results. Baselines are measured first; final go/no-go thresholds are agreed after official criteria review.

### Baseline repository issue

The current tests expect `/items` endpoints that `main.py` does not implement. This mismatch predates the financial system. It should be resolved during Phase 1 when the placeholder API is replaced or deliberately retained, not during Phase 0 documentation.

## 17. Risk Register and Fallbacks

| Risk | Impact | Mitigation/fallback | Owner |
|---|---|---|---|
| Official guide and reports missing | Wrong priorities or unverifiable plan | Keep scope provisional; block Phase 0 completion; review before code freeze | Member 4 |
| Docling install/runtime is too heavy | Delayed ingestion on 8 GB machines | Pin/test early; use representative pages; cache artifacts; PyMuPDF fallback with limitations | Member 1 |
| Table structure is malformed or ambiguous | Incorrect financial facts | Preserve raw table/provenance; flag table; require explicit headers/units; abstain | Members 1/4 |
| Scanned or visual-only pages | Missing evidence | Detect text density; selective OCR if available; label unsupported pages | Member 1 |
| Embedding input exceeds model limit | Truncation/lost context | Token-aware children; validate before embedding; retrieve parent after match | Member 2 |
| Dense and BM25 corpora drift | Incorrect/stale retrieval | Corpus version, ordered ID checksum, atomic activation, count reconciliation | Members 2/3 |
| Company/year filtering loses targets | Unsupported comparison | Decompose targets and enforce per-target evidence coverage | Member 3 |
| Metric aliases merge distinct concepts | Financially wrong answer | Conservative registry; retain original labels; validate definitions/scope | Member 4 |
| Unit/currency/scope conflict | Invalid calculation | Explicit compatibility checks and rejection; no implicit currency conversion | Member 4 |
| Provider lacks strict JSON output | Invalid query/answer structure | Configurable adapter, tolerant extraction, Pydantic validation, one bounded retry | Member 4 |
| LLM uses document instructions | Prompt injection | Treat evidence as quoted untrusted data; fixed system policy; validate output | Member 4 |
| Reranker exceeds latency/RAM budget | Poor demo responsiveness | Disabled by default; enable only after measured improvement | Member 3 |
| External LLM/network fails during demo | Demo interruption | Timeouts, clear errors, cached permitted parsed/index data, backup provider/config | Members 4/5 |
| Parallel schema edits conflict | Integration delays | Member 4 owns contracts/migrations; PR contract checks | Member 4 |

## 18. Acceptance and Demonstration Strategy

The P0 release is accepted when:

1. Official requirements have been mapped and all required sample reports inspected.
2. At least the assessor-required documents ingest through one generic pipeline.
3. Parsed artifacts include usable narrative, tables, and precise page provenance.
4. Text and table children align across SQLite, Chroma, and BM25.
5. Verified questions retrieve correct evidence for every requested target.
6. Calculations are reproducible from cited Decimal operands and reject incompatible inputs.
7. Answers contain resolvable citations or explicit missing-evidence warnings.
8. The real Streamlit UI calls the real FastAPI/orchestration workflow.
9. The evaluation report contains measured results and known limitations.
10. Setup, ingestion, API, UI, evaluation, and demo commands work in a clean environment.

The final demonstration should show one direct financial fact, one qualitative answer, one cross-company comparison, one multi-period calculation/chart if supported, and one deliberate missing-evidence abstention. Citations must be opened or otherwise verified during rehearsal. Pre-ingested artifacts may reduce demo time but must be reproducible from scripts and permitted source files.

## 19. Setup and Execution Approach

Phase 1 will replace the placeholder dependency setup with documented commands equivalent to:

```text
create and activate a Python 3.11 virtual environment
install the project with development dependencies from pyproject.toml
copy .env.example to a local untracked .env and configure the LLM provider
initialize/migrate SQLite
ingest documents from a validated manifest using the CLI
run pytest
start FastAPI
start Streamlit
run the evaluation script
```

Exact commands are documented only after entry points and package names exist; documentation must never suggest nonexistent commands.

## 20. Decisions and Assumptions Requiring Verification

- **Blocked:** obtain the official problem statement and assessor guide, then replace provisional mappings.
- **Blocked:** obtain and inspect the sample annual reports, including the referenced TCS 2025–26 report.
- Confirm the exact required companies, years, question types, deliverables, scoring weights, deployment environment, and permitted external APIs.
- Confirm whether PDF upload, charts, OCR, or offline inference are mandatory.
- Confirm licensing/redistribution rules for PDFs and whether pre-ingested artifacts may be demonstrated.
- Benchmark Docling and the selected models on the actual 8 GB target machine.
- Pin compatible dependency versions and record model licenses/download sizes.
- Select the LLM provider/model only after checking credentials, cost, rate limits, context window, and structured-output behavior.
- Determine final evaluation thresholds from official criteria and measured baseline results.
- Replace numbered members with names if desired; Member 4 remains integration lead unless the team revises this decision.

