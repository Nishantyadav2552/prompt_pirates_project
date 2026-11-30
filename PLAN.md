# Financial Annual-Report Intelligence — Implementation Plan

## 1. Goal and verified requirements

Build a hackathon-ready assistant that compares **TCS, Infosys, and HCLTech only**, using their annual reports as the sole evidence source.

### Mandatory outcomes

| ID | Requirement | Acceptance criteria |
|---|---|---|
| R1 | Three-company comparison chart | One Plotly chart contains all three companies; every value uses the same metric definition, scope, unit, and fiscal year, or prominently states a mismatch; every value links to company, report, and PDF page. |
| R2 | Grounded report Q&A | Streamlit question box returns evidence-only answers with citations; demo includes three answerable and two unanswerable questions; absent evidence returns exactly **`Not found in the reports`** with no guess. |

The official problem statement prioritizes working end-to-end behavior, citation accuracy, honest refusal, and chart traceability over UI polish. It also requires a README source register/run steps/failed attempts/team contributions, three tested iteration commits, and a 300-word `REPORT.md` in the final submission. Those later deliverables are tracked but are not created in this planning task.

### Scope

- FY2025–26 integrated/annual reports for TCS, Infosys, and HCLTech.
- Consolidated financial facts by default; standalone values are stored but never silently mixed.
- Financial comparisons plus qualitative report questions.
- Report PDFs only at answer time—no news, market data, broker research, investment advice, or model world knowledge.

## 2. Source review and constraints

### Inspected

- `PROBLEM.md`: official challenge statement and assessment summary.
- `Architecture.md`: preprocessing and system architecture covering block-level text/table/KPI/chart/figure classification, validated processed-document JSON, hierarchical chunking, structured metric extraction, dual online pipelines, and programmatic citations. This plan keeps its P0 data contracts while deferring expensive visual interpretation.
- Current repository: placeholder FastAPI root/health service, unpinned `fastapi`/`uvicorn`, and tests that expect missing `/items` routes. There is no financial-RAG implementation yet.
- TCS Integrated Annual Report FY2025–26: long mixed-layout report with narrative, BRSR, standalone/consolidated statements, comparison years, and exceptional-item adjustments.
- Infosys Integrated Annual Report FY2025–26: 383-page mixed narrative/table report with standalone and consolidated financial sections.
- HCLTech FY2025–26 official annual-report landing page and report link; the 15.9 MB PDF exceeded the remote reader limit and still needs local parser validation.

### Missing inputs

The assessor guide was not present in the repository or session attachments. `Architecture.md` supplies the preprocessing architecture in textual/Mermaid form, but no separate source image was attached. The missing assessor guide remains a Phase 0 blocker; when supplied, official requirements override this plan.

### Report-specific design consequences

- Store both zero-based PDF page index and printed page label; citations display the PDF page number and optional printed label.
- Preserve fiscal period, currency, scale, consolidated/standalone scope, accounting basis, original metric label, and exceptional-item/adjustment status.
- Treat adjusted and reported margins/profits as different metrics.
- Never infer missing table headers or units.
- Default R1 candidate: **FY2025–26 consolidated revenue from operations in INR crore**, subject to verification across all three reports. If definitions differ, label the differences or choose another validated metric.

## 3. Architecture

### Offline ingestion

```mermaid
flowchart TD
  PDF[TCS / Infosys / HCLTech PDF] --> LOAD[Validate, hash, register]
  LOAD --> DOCLING[Docling layout parse]
  DOCLING --> PYMUPDF[PyMuPDF inspection and selective fallback]
  PYMUPDF --> CLASSIFY[Block-level content classification]
  CLASSIFY --> TEXT[Text cleaning]
  CLASSIFY --> TABLE[Structured tables]
  CLASSIFY --> KPI[KPI candidates]
  CLASSIFY --> VISUAL[Charts, figures, diagrams]
  CLASSIFY --> FALLBACK[Fallback blocks and warnings]
  TEXT --> VALIDATE[Pydantic and cross-reference validation]
  TABLE --> VALIDATE
  KPI --> VALIDATE
  VISUAL --> VALIDATE
  FALLBACK --> VALIDATE
  VALIDATE --> JSON[ParsedDocument JSON]
  VALIDATE --> ASSETS[Rendered visual assets]
  JSON --> CHUNK[Chunking]
  JSON --> METRICS[Metric extraction]
```

#### Preprocessing stages

1. **Load and register.** Accept a local PDF plus validated manifest metadata for one of the three companies. Verify the PDF signature/readability, calculate SHA-256, assign a stable `document_id`, reject conflicting duplicates, record page count/PDF metadata, and validate the fiscal period from report content or the manifest rather than the filename. Output `LoadedDocument`; store the immutable PDF under `data/raw/` and the registry row in PostgreSQL.
2. **Docling primary parse.** Extract headings, paragraphs, lists, captions, tables, images, reading order, section hierarchy, page association, and bounding boxes. Cache the raw Docling artifact by file hash + parser/config version so downstream debugging does not reparse the PDF.
3. **PyMuPDF support and fallback.** Independently map one-based physical PDF pages, printed labels when detectable, text density, embedded images, and page dimensions. Use PyMuPDF text or rendered-region fallback only for empty/broken Docling blocks or pages. Mark every block with `extraction_method`; never silently replace good Docling output or merge conflicting values. Detect scanned/empty pages and record warnings; OCR remains selective and non-blocking.
4. **Classify blocks, not pages.** Classify each layout region as `heading`, `paragraph`, `list`, `table`, `kpi`, `dashboard`, `chart`, `figure`, `diagram`, or `fallback`. A page may contain several types. Retain the original block ID, reading order, section path, page, bounding box, parser confidence, and source evidence.
5. **Clean text safely.** Produce `cleaned_text` for retrieval while retaining `original_text`. Normalize Unicode/whitespace, reconstruct paragraphs, repair obvious line-wrap hyphenation, and remove repeated headers/footers only when detected consistently. Preserve numbers, signs, parentheses, currencies, percentages, abbreviations, footnote markers, and section hierarchy. Never guess or silently repair corrupted numeric text.
6. **Extract structured tables.** Preserve table title/caption, nested column header paths, row label paths, original cells, merged-cell spans, currency, scale/unit, financial periods, reporting scope, footnotes, page/bounding-box provenance, and source excerpt. A normalized cell value is optional and never overwrites `value_original`. Merge continuation pages only when headers/column structure match; otherwise export separate fragments with a shared continuation hint. PostgreSQL later stores the original table JSONB; searchable text is generated only by the chunker.
7. **Extract KPI candidates.** From explicit KPI cards/dashboards, capture original label/value, currency, unit/scale, financial period, nearby context, extraction method, and provenance. KPI output is always a candidate (`unverified` by default) until metric validation reconciles it with report evidence; missing values never become zero.
8. **Extract charts.** Render/save the chart region because vector graphics may not be embedded images. Capture chart type if known, title, caption, axis labels, legend labels, available data labels, units, asset path, and provenance. Extract data points only from explicit printed labels/table companions—never estimate values from bar height or line position. Any inferred/vision-assisted interpretation is marked `unverified` with warnings.
9. **Extract figures and diagrams.** Save business-model diagrams, AI-strategy diagrams, timelines, risk matrices, and infographics as image assets. Store type, title, caption, nearby associated text, available labels, asset path, checksum, and provenance. Searchable descriptions use only captions/nearby text in P0; advanced visual interpretation is deferred.
10. **Fallback without aborting the report.** Preserve raw text/layout data, render the affected page/region when useful, retain page/bounding box/source excerpt, assign `fallback` status, and emit a structured warning. Failure of one table or visual must not fail unrelated pages.
11. **Validate and export.** Pydantic validates required fields, unique IDs, page bounds, bounding boxes, table row/column references, asset existence/checksums, section and document references, enum/status values, and source-evidence presence. Cross-reference validation runs before atomic JSON export. Invalid critical metadata fails the document; recoverable block failures remain exported with warnings.

#### Preprocessing storage and priority

```text
data/raw/{document_id}.pdf
data/cache/docling/{file_hash}/{parser_config_hash}/...
data/parsed/{document_id}/parsed_document.v1.json
data/parsed/{document_id}/assets/charts/{chart_id}.png
data/parsed/{document_id}/assets/figures/{figure_id}.png
data/parsed/{document_id}/assets/fallback/{block_id}.png
```

Paths stored in JSON are repository-relative POSIX paths plus a checksum. PDFs, caches, parsed JSON, and images are generated artifacts and remain out of Git. P0 quality gates text and tables first; KPI candidates and visual asset preservation follow, while vision-based interpretation cannot block R1/R2.

The validated JSON feeds two independent consumers: `chunk_document(parsed_document)` and `extract_metric_candidates(parsed_document)`. Downstream ingestion stores parents/tables/facts in PostgreSQL, child vectors in Chroma, and the identical child corpus in BM25. Index publication still requires PostgreSQL/Chroma/BM25 ID and count reconciliation.

### Online query processing: two evidence pipelines

```mermaid
flowchart LR
  Q[Question] --> GRAPH[LangGraph query plan]
  GRAPH -->|known metric/chart| SQL[Pipeline A: PostgreSQL metric lookup]
  GRAPH -->|qualitative/missing metric| RAG[Pipeline B: Hybrid RAG]
  SQL --> CHECK[Evidence/comparability validator]
  SQL -->|missing or ambiguous| RAG
  RAG --> DENSE[Chroma dense search]
  RAG --> SPARSE[Filtered BM25]
  DENSE --> RRF[RRF]
  SPARSE --> RRF
  RRF --> RERANK[Cross-encoder rerank]
  RERANK --> PARENT[PostgreSQL parent/provenance lookup]
  PARENT --> CHECK
  CHECK -->|insufficient| REFUSE[Not found in the reports]
  CHECK -->|supported| ANSWER[LangChain grounded generation]
  ANSWER --> CITE[Citation + numeric validation]
  CITE --> API[FastAPI response]
  API --> UI[Streamlit + Plotly]
```

LangGraph nodes are deterministic and bounded:

1. `plan_query`: identify intent, company targets, metric, fiscal years, scope, and comparison/calculation needs.
2. `lookup_metrics`: query PostgreSQL for exact verified facts.
3. `retrieve_evidence`: run company-filtered dense and BM25 search, fuse by child ID using RRF, then cross-encoder rerank.
4. `expand_context`: retrieve bounded parent context while retaining the exact matched child for citation.
5. `validate_evidence`: require coverage for each requested company/period and compatible definitions/units/scope.
6. `calculate_or_chart`: use `Decimal`; no LLM arithmetic.
7. `generate_answer`: LangChain model adapter uses only supplied evidence.
8. `validate_response`: reject unknown citation IDs and unsupported numeric claims; retry once, then refuse safely.

No node loops indefinitely. PostgreSQL lookup falls back to RAG when a metric is absent; RAG may store a fact only after validation and provenance capture.

## 4. Shared contracts and storage

Pydantic models are frozen before parallel implementation. `ParsedDocument` is the canonical preprocessing and JSON-export contract. The earlier `ProcessedDocument` name in `Architecture.md` is a compatibility alias to `ParsedDocument`, not a second wire format. Existing downstream `ParentChunk`, `Chunk`, `FinancialFact`, `QueryPlan`, `RetrievedEvidence`, `CalculationResult`, `Citation`, `AnswerResponse`, and `ChartResponse` contracts remain unchanged.

### Exact `ParsedDocument` contract (schema version `1.0`)

```python
class BoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float

class Provenance(BaseModel):
    document_id: str
    pdf_page: int                 # one-based physical PDF page
    printed_page: str | None = None
    section_path: list[str] = Field(default_factory=list)
    block_id: str | None = None
    bbox: BoundingBox | None = None
    table_id: str | None = None
    row_indices: list[int] = Field(default_factory=list)
    column_indices: list[int] = Field(default_factory=list)
    source_excerpt: str | None = None

class DocumentRecord(BaseModel):
    document_id: str
    company_id: Literal["tcs", "infosys", "hcltech"]
    company_name: str
    report_title: str
    report_year: str
    reporting_period_start: date
    reporting_period_end: date
    original_filename: str
    source_url: HttpUrl
    local_file_path: str
    file_sha256: str
    page_count: int
    parser_name: str
    parser_version: str
    parser_config_hash: str

class Section(BaseModel):
    section_id: str
    parent_section_id: str | None = None
    title: str
    level: int
    reading_order: int
    provenance: list[Provenance]

class TextBlock(BaseModel):
    block_id: str
    block_type: Literal["heading", "paragraph", "list"]
    section_id: str | None = None
    reading_order: int
    original_text: str
    cleaned_text: str
    extraction_method: Literal["docling", "pymupdf", "ocr", "combined"]
    provenance: list[Provenance]
    warnings: list[str] = Field(default_factory=list)

class TableColumn(BaseModel):
    column_index: int
    header_path: list[str]
    financial_period: str | None = None
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None

class TableCell(BaseModel):
    row_index: int
    column_index: int
    value_original: str
    value_normalized: str | None = None
    row_span: int = 1
    column_span: int = 1
    provenance: list[Provenance]

class TableRow(BaseModel):
    row_index: int
    label_path: list[str]
    cells: list[TableCell]

class ParsedTable(BaseModel):
    table_id: str
    section_id: str | None = None
    title: str | None = None
    caption: str | None = None
    columns: list[TableColumn]
    rows: list[TableRow]
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    reporting_scope: Literal["consolidated", "standalone", "segment", "unknown"]
    financial_periods: list[str] = Field(default_factory=list)
    footnotes: list[str] = Field(default_factory=list)
    continuation_of: str | None = None
    extraction_method: str
    verification_status: Literal["verified_structure", "unverified"]
    provenance: list[Provenance]
    warnings: list[str] = Field(default_factory=list)

class KPIBlock(BaseModel):
    kpi_id: str
    section_id: str | None = None
    original_label: str
    raw_value: str
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    reporting_period: str | None = None
    context: str | None = None
    extraction_method: str
    verification_status: Literal["candidate", "verified", "rejected"] = "candidate"
    provenance: list[Provenance]
    warnings: list[str] = Field(default_factory=list)

class ChartDataPoint(BaseModel):
    label: str
    value_original: str
    series: str | None = None
    verification_status: Literal["explicit_label", "unverified"]

class ChartBlock(BaseModel):
    chart_id: str
    section_id: str | None = None
    chart_type: str | None = None
    title: str | None = None
    caption: str | None = None
    x_axis_label: str | None = None
    y_axis_label: str | None = None
    legend_labels: list[str] = Field(default_factory=list)
    available_labels: list[str] = Field(default_factory=list)
    data_points: list[ChartDataPoint] = Field(default_factory=list)
    unit: str | None = None
    asset_path: str
    asset_sha256: str
    interpretation_status: Literal["metadata_only", "verified_labels", "unverified"]
    provenance: list[Provenance]
    warnings: list[str] = Field(default_factory=list)

class FigureBlock(BaseModel):
    figure_id: str
    figure_type: str | None = None
    section_id: str | None = None
    title: str | None = None
    caption: str | None = None
    associated_text: str | None = None
    available_labels: list[str] = Field(default_factory=list)
    searchable_description: str | None = None
    asset_path: str
    asset_sha256: str
    interpretation_status: Literal["metadata_only", "unverified"]
    provenance: list[Provenance]
    warnings: list[str] = Field(default_factory=list)

class FallbackBlock(BaseModel):
    block_id: str
    attempted_type: str | None = None
    raw_text: str | None = None
    asset_path: str | None = None
    extraction_method: str
    provenance: list[Provenance]
    warnings: list[str]

class ExtractionWarning(BaseModel):
    code: str
    message: str
    severity: Literal["info", "warning", "error"]
    pdf_page: int | None = None
    block_id: str | None = None

class ExtractionSummary(BaseModel):
    status: Literal["complete", "complete_with_warnings", "failed"]
    page_count: int
    empty_pages: list[int] = Field(default_factory=list)
    scanned_pages: list[int] = Field(default_factory=list)
    fallback_pages: list[int] = Field(default_factory=list)
    block_counts: dict[str, int]

class ParsedDocument(BaseModel):
    schema_version: Literal["1.0"]
    document: DocumentRecord
    sections: list[Section]
    text_blocks: list[TextBlock]
    tables: list[ParsedTable]
    kpis: list[KPIBlock]
    charts: list[ChartBlock]
    figures: list[FigureBlock]
    fallback_blocks: list[FallbackBlock]
    extraction_summary: ExtractionSummary
    warnings: list[ExtractionWarning]
```

The exported JSON uses these field names exactly, ISO-8601 dates, UTF-8, JSON numbers only for structural coordinates/indices, and strings for extracted financial values to avoid precision loss. Empty collections are emitted as `[]`; optional unknown values are `null`, never fabricated. All IDs are unique within a document. Every content item has non-empty provenance, and every referenced section/table/document/asset must exist.

### Preprocessing module interfaces

```python
load_document(path: Path, metadata: DocumentRecordInput) -> LoadedDocument
parse_with_docling(document: LoadedDocument) -> DoclingParseResult
inspect_with_pymupdf(document: LoadedDocument) -> PDFInspection
classify_content(docling: DoclingParseResult, pdf: PDFInspection) -> ClassifiedBlocks
process_text(blocks: ClassifiedBlocks) -> list[TextBlock]
process_tables(blocks: ClassifiedBlocks) -> list[ParsedTable]
extract_kpis(blocks: ClassifiedBlocks) -> list[KPIBlock]
extract_charts(blocks: ClassifiedBlocks, asset_dir: Path) -> list[ChartBlock]
extract_figures(blocks: ClassifiedBlocks, asset_dir: Path) -> list[FigureBlock]
process_fallbacks(blocks: ClassifiedBlocks, asset_dir: Path) -> list[FallbackBlock]
validate_parsed_document(document: ParsedDocument) -> ValidationReport
export_parsed_document(document: ParsedDocument, output_dir: Path) -> ArtifactManifest

parse_document(path: Path, metadata: DocumentRecordInput) -> ParsedDocument
chunk_document(document: ParsedDocument) -> ChunkBundle
extract_metric_candidates(document: ParsedDocument) -> list[MetricCandidate]
```

`parse_document` orchestrates the preceding preprocessing interfaces and returns only a fully validated contract. It raises a typed document-level error for invalid PDF/identity/critical cross-references; recoverable block failures are represented in `fallback_blocks` and `warnings`. Chunking consumes cleaned text plus original evidence, structured tables, and verified-label visual metadata. Metric extraction consumes tables and KPI candidates first and must not treat an unverified visual interpretation as a fact.

### Fixtures and preprocessing acceptance criteria

Maintain small legal fixtures plus expected `ParsedDocument` JSON snapshots:

- two-column narrative with headings, lists, repeated header/footer, and a printed-page offset;
- financial table with nested/merged headers, two fiscal years, INR crore scale, negatives in parentheses, footnotes, and consolidated/standalone labels;
- multi-page table continuation and a deliberately non-matching fragment;
- KPI/dashboard cards with one missing value to prove it is not converted to zero;
- vector chart with explicit data labels and a chart without labels;
- captioned AI-strategy diagram and an unlabeled figure;
- empty/scanned page and a malformed table that exercise PyMuPDF/fallback behavior.

Preprocessing is accepted when:

- repeated runs for the same file/config produce stable IDs and equivalent JSON;
- every block/table/cell/asset resolves to valid one-based PDF page provenance and in-page bounding boxes;
- original text/cell values and source excerpts survive cleaning/normalization unchanged;
- table headers, rows, periods, units, scope, footnotes, merged spans, and continuation decisions match fixture expectations;
- chart/figure assets exist, match their checksums, retain captions/available labels, and uncertain interpretations are `unverified`;
- malformed or unsupported blocks generate warnings/fallback records without losing valid neighboring content;
- Pydantic JSON round-trip validation succeeds and both chunking and metric-extraction contract tests consume the same fixture without adapters;
- representative TCS, Infosys, and HCLTech pages pass manual page/citation inspection before full-report ingestion.

### Preserved downstream contracts

- `ParentChunk`, `Chunk`: text/table type, document/company/section, content, embedding text, parent link, provenance.
- `FinancialFact`: canonical/original metric, original and normalized `Decimal` values, currency, unit/scale, period, scope, adjustment basis, source chunk.
- `QueryPlan`, `RetrievedEvidence`, `CalculationResult`, `Citation`, `AnswerResponse`, `ChartResponse`: unchanged.

Stable module boundaries:

```python
index_chunks(bundle) -> IndexResult
lookup_metrics(targets) -> list[FinancialFact]
hybrid_retrieve(query_plan) -> list[RetrievedEvidence]
calculate(request) -> CalculationResult
run_query(query_request) -> AnswerResponse
build_comparison(metric_request) -> ChartResponse
```

### PostgreSQL

Use Psycopg 3 `ConnectionPool`; all access is through repository classes and parameterized SQL. Core tables:

- `documents`, `ingestion_runs`
- `parent_chunks`, `child_chunks`, `provenance`, `tables`
- `financial_facts`
- `index_versions`

Required indexes cover company/report year, metric/company/period/scope, parent ID, document/page, and active index version. PostgreSQL is authoritative; Chroma and BM25 are derived indexes.

## 5. Target repository and ownership

Create modules only as their phase begins—do not generate empty boilerplate.

```text
config/                     document manifest, metric aliases, retrieval settings
data/                       ignored PDFs, parsed cache, Chroma/BM25 artifacts
src/
  schemas/                  shared Pydantic models
  ingestion/                registry, PyMuPDF inspection, Docling parser
  chunking/                 narrative and table chunkers
  storage/                  Psycopg pool/repositories, Chroma adapter
  retrieval/                dense, BM25, RRF, reranker, parent lookup
  financial/                fact validation, normalization, calculations
  orchestration/            LangGraph state, nodes, graph
  generation/               LangChain provider, prompts, citations
  api/                      FastAPI app/routes
frontend/                   Streamlit and Plotly UI
scripts/                    ingest, index, evaluate
evaluation/                 five demo questions and expected evidence
tests/                      unit, contract, integration, end-to-end
README.md                   sources, run steps, failures, contributions
REPORT.md                   required final 300-word submission
```

| Member | Ownership | Integration deliverable |
|---|---|---|
| 1 | PDF registry, PyMuPDF/Docling parsing, normalization, provenance | `ParsedDocument` fixtures and cached artifacts |
| 2 | Chunking, BGE embeddings, Chroma, BM25, index versioning | Aligned searchable corpus |
| 3 | Hybrid retrieval, RRF, cross-encoder, retrieval evaluation | `hybrid_retrieve()` with cited evidence |
| 4 | Integration lead; schemas, PostgreSQL, metrics, LangGraph/LangChain | `run_query()` and `build_comparison()` |
| 5 | FastAPI, Streamlit, Plotly, end-to-end tests, demo/report | Working R1/R2 interface |

Shared schemas, database migrations, settings, and dependency changes require Member 4 review. Every owner supplies contract-compatible fixtures so parallel work does not wait for upstream code.

## 6. MVP priorities and iterations

### Iteration 1 — R1 vertical slice

- Freeze contracts and manifest for the three FY2025–26 reports.
- Parse only the pages needed for one comparable metric.
- Store three verified facts with provenance in PostgreSQL.
- Expose a real API response and Plotly three-company chart.
- Test metric compatibility, unit/year labels, and citation resolution.
- Commit a working increment and record failed attempts.

### Iteration 2 — R2 vertical slice

- Ingest/chunk/index sufficient report content for the five demo questions.
- Implement BGE dense search, filtered BM25, RRF, required cross-encoder reranking, and parent lookup.
- Implement LangGraph routing from PostgreSQL to RAG fallback and exact refusal behavior.
- Demonstrate three answerable and two deliberately unanswerable questions.
- Commit a tested increment and record failed attempts.

### Iteration 3 — integration and hardening

- Full-report ingestion for all three companies; reconcile all index versions.
- Validate citations, comparison coverage, numerical claims, failures, and latency.
- Complete README source register/run steps/failures/contributions and 300-word `REPORT.md`.
- Rehearse judge-supplied answerable and unanswerable questions; commit before code freeze.

### P1 only after R1/R2 work

- Additional metrics/charts, earlier years, richer query decomposition, PDF previews, and performance tuning.

### Explicitly excluded

- Companies other than TCS, Infosys, and HCLTech; external knowledge; investment advice; OCR-first processing; knowledge graphs; fine-tuning; autonomous agents; distributed infrastructure.

## 7. Tests and definition of done

Minimum tests:

- Parser preserves pages, headings, tables, negative values, units, and standalone/consolidated scope.
- Table children retain headers/periods/units and link to a valid parent/provenance record.
- Re-ingestion is idempotent; PostgreSQL/Chroma/BM25 IDs and active version match.
- Metric lookup returns only compatible facts; zero denominators and incompatible comparisons fail safely.
- RRF uses ranks, not raw score addition; retrieval is filtered independently for each company.
- Every answer citation resolves to supplied evidence and an actual report page.
- Unsupported questions return exactly `Not found in the reports`.
- R1 chart contains exactly the three companies with metric, unit, fiscal year, scope, and citations.
- API/UI tests prove the real pipeline is used; no hardcoded demo answers.

P0 is done only when R1 and R2 run end to end, the five demo questions pass, all three reports are registered from official URLs, and the required README/REPORT/submission checkpoints are complete.

## 8. Open verification items

- Obtain and review the assessor guide. If a separate raster preprocessing image exists beyond `Architecture.md`, archive it and verify that it introduces no additional contract fields.
- Download HCLTech’s report locally and validate Docling/PyMuPDF extraction.
- Confirm final R1 metric definitions across all three reports before storing chart facts.
- Resolve contradictory problem-statement timings (`REPORT.md`/commit at 4:00 pm versus code freeze at 6:30 pm) with organizers; follow the earlier deadline until clarified.
- Pin mutually compatible package versions after a clean 8 GB RAM installation test.

