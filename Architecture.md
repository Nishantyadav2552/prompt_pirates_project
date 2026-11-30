# Financial Intelligence & Annual Report Analysis System

## 1. Project Overview

### Objective

Build an AI-powered financial intelligence system that analyzes and compares Indian IT services companies exclusively using their annual reports.

Initially supported companies:

- TCS
- Infosys
- HCLTech

The system must support:

- Financial metric extraction.
- Financial metric normalization.
- Cross-company comparison.
- Historical financial trends.
- Natural-language question answering.
- Qualitative analysis.
- Financial calculations.
- Comparison charts.
- Page-level source citations.
- Explicit refusal when evidence is unavailable.

The architecture must support additional companies and annual reports without requiring company-specific implementation changes.

### Mandatory Hackathon Requirements

**R1 — Comparison Chart**

Generate at least one comparison chart for three companies using verified financial metrics with comparable units, fiscal years and source citations.

**R2 — Grounded Question Answering**

Answer questions exclusively using annual report evidence.

- Every factual answer must have citations.
- Demonstrate three answerable questions.
- Demonstrate two unanswerable questions.
- Return "Not found in the reports" when evidence is insufficient.

Retrieval quality, citation accuracy and refusal behaviour have higher priority than UI polish.

---

# PART A — HIGH-LEVEL ARCHITECTURE

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Programming language | Python |
| Document parsing | Docling |
| PDF processing | PyMuPDF |
| Table processing | Pandas |
| Image processing | Pillow |
| Runtime validation | Pydantic |
| Structured database | PostgreSQL |
| Database driver | Psycopg 3 + psycopg_pool |
| Vector database | Persistent ChromaDB |
| Embedding framework | Sentence Transformers |
| Embedding model | BAAI/bge-small-en-v1.5 |
| Sparse retrieval | BM25 |
| Retrieval fusion | Reciprocal Rank Fusion |
| Reranking | Cross-encoder/ms-marco-MiniLM-L-6-v2 |
| LLM integration | LangChain |
| LLM provider | Configurable OpenRouter model |
| Workflow orchestration | LangGraph |
| Backend | FastAPI |
| Frontend | Streamlit |
| Visualization | Plotly |
| Testing | Pytest |
| Configuration | Pydantic Settings + YAML |
| Dependency management | pyproject.toml |

Use CPU-compatible models, cached artifacts and configurable batch sizes.

Avoid unnecessary microservices, distributed processing, fine-tuning and autonomous multi-agent systems.

---

## 3. Overall System Architecture

The system consists of two independent pipelines:

1. Offline document ingestion and knowledge preparation.
2. Online query processing and financial analysis.

```mermaid
flowchart TD
    subgraph OFFLINE[Offline Ingestion Pipeline]
        A[Annual Report PDFs]
        A --> B[Document Preprocessing]
        B --> C[Validated Structured JSON]
        B --> D[Extracted Visual Assets]
        C --> E[Hierarchical and Table-aware Chunking]
        C --> F[Hybrid Metric Extraction]
        E --> G[Unified Chunk Representation]
        G --> H[Embedding Generation]
        G --> I[BM25 Indexing]
        G --> J[Parent and Child Persistence]
        F --> K[Financial Normalization]
        K --> L[Fact Validation]
    end

    subgraph STORAGE[Storage Layer]
        PG[(PostgreSQL)]
        VD[(ChromaDB)]
        BM[(BM25 Corpus)]
        FS[(PDF and Visual Assets)]
    end

    H --> VD
    I --> BM
    J --> PG
    L --> PG
    D --> FS
    A --> FS

    subgraph ONLINE[Online Query Pipeline]
        U[User Interface]
        U --> API[FastAPI Backend]
        API --> LG[LangGraph Workflow]
        LG --> QU[Query Understanding]
        QU --> RT{Query Router}
        RT --> ML[Structured Metric Lookup]
        RT --> RAG[Hybrid RAG]
        ML --> CHECK{Complete Evidence?}
        CHECK -->|No or Partial| RAG
        CHECK -->|Yes| EV[Evidence Collection]
        RAG --> EV
        EV --> VAL[Evidence Validation]
        VAL --> CALC[Financial Calculations]
        CALC --> GEN[Answer Generation]
        GEN --> CIT[Citation Validation]
        CIT --> OUT[Answer and Chart Data]
        OUT --> U
    end

    ML --> PG
    RAG --> PG
    RAG --> VD
    RAG --> BM
```

The structured metric extraction branch and chunking branch should run independently where possible.

Metric extraction initially references original source blocks or table cells. After indexing, those references can be associated with searchable chunk IDs.

---

## 4. High-Level Offline Ingestion Workflow

```mermaid
flowchart TD
    A[Annual Report PDF]
    A --> B[Document Registration]
    B --> C[Layout-aware Parsing]
    C --> D[Content Classification]

    D --> E[Text Processing]
    D --> F[Table Processing]
    D --> G[KPI Processing]
    D --> H[Chart Processing]
    D --> I[Figure Processing]
    D --> J[Fallback Processing]

    E --> K[Schema Validation]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K

    K --> L[Processed Document JSON]

    L --> M[Text and Table Chunking]
    L --> N[Metric Candidate Extraction]

    M --> O[Common Chunk Schema]
    O --> P[Embedding and BM25 Indexing]
    O --> Q[Parent and Metadata Storage]

    N --> R[Hybrid Metric Matching]
    R --> S[Normalization]
    S --> T[Fact Validation]

    P --> U[(ChromaDB and BM25)]
    Q --> V[(PostgreSQL)]
    T --> V
```

### Offline Pipeline Outputs

- Standardized document JSON files.
- Extracted chart and figure assets.
- Structured financial tables.
- Parent and child chunks.
- Dense vector embeddings.
- BM25 searchable corpus.
- Verified financial facts.
- Source provenance.
- Ingestion reports and extraction warnings.

Document parsing and embedding must not be repeated during normal user queries.

---

## 5. High-Level Online Query Workflow

```mermaid
flowchart TD
    A[User Question]
    A --> B[Query Understanding]
    B --> C[Company Period Metric Resolution]
    C --> D[Query Decomposition]

    D --> E{Query Type}

    E -->|Numerical| F[Metric Lookup]
    E -->|Qualitative| H[Hybrid RAG]
    E -->|Mixed| F

    F --> G{Fact Coverage}

    G -->|Complete| I[Verified Facts]
    G -->|Partial or Missing| H

    H --> J[Retrieved Evidence]

    I --> K[Merge Evidence]
    J --> K

    K --> L[Evidence Validation]
    L --> M{Evidence Status}

    M -->|Sufficient| N[Deterministic Calculations]
    M -->|Partial| O[Supported Partial Answer]
    M -->|Absent| P[Not Found in Reports]

    N --> Q[Grounded Answer Generation]
    O --> Q

    Q --> R[Citation Validation]
    R --> S[Response Formatting]
    S --> T[Answer Citations and Charts]
```

Mixed queries must execute qualitative retrieval when required, even if all numerical facts are available.

Preserve successful metric lookup results when RAG is invoked for missing facts.

---

## 6. Storage Architecture

Use three logical searchable storage layers and one artifact layer.

```mermaid
flowchart LR
    A[Processed Documents] --> B[(PostgreSQL)]
    A --> C[Unified Child Chunks]

    C --> D[Embedding Model]
    D --> E[(ChromaDB)]

    C --> F[Tokenization]
    F --> G[(BM25 Corpus)]

    C --> B
    A --> H[Financial Extraction]
    H --> B

    A --> I[Visual Assets and PDFs]
```

### PostgreSQL — Authoritative Storage

Stores:

- Company metadata.
- Document metadata.
- Structured tables.
- Parent chunks.
- Child chunks.
- Complete provenance.
- Visual asset metadata.
- Canonical metric definitions.
- Extracted financial facts.
- Verification status.

### ChromaDB — Dense Retrieval

Stores:

- Searchable child IDs.
- Child embeddings.
- Searchable child content.
- Filterable scalar metadata.

### BM25 — Sparse Retrieval

Stores or reconstructs:

- Tokenized child corpus.
- Child IDs.
- Corpus version.
- Searchable financial terms and numbers.

### File Storage

Stores:

- Original annual report PDFs.
- Preprocessed JSON files.
- Extracted chart images.
- Extracted diagrams.
- Cached parsing artifacts.

PostgreSQL is the source of truth. ChromaDB and BM25 are derived search indexes.

All three storage layers must reference the same child chunk IDs.

---

# PART B — LOW-LEVEL ARCHITECTURE

## 7. Document Preprocessing Pipeline

### Objective

Convert complex annual report PDFs into validated, structured and traceable document representations.

### Workflow

```mermaid
flowchart TD
    A[Input PDF]
    A --> B[Document Loader]
    B --> C[PDF Validation]
    C --> D[Document Metadata Extraction]
    D --> E[Docling Layout-aware Parsing]
    E --> F[PyMuPDF Supporting Extraction]
    F --> G[Content Block Classification]

    G --> H[Text Processor]
    G --> I[Table Processor]
    G --> J[KPI Processor]
    G --> K[Chart Processor]
    G --> L[Figure Processor]
    G --> M[Fallback Processor]

    H --> N[Processed Content]
    I --> N
    J --> N
    K --> N
    L --> N
    M --> N

    N --> O[Pydantic Validation]
    O --> P[Cross-reference Validation]
    P --> Q[JSON Export]
    P --> R[Visual Asset Export]
    P --> S[Extraction Summary]
```

### Step 1 — Document Loader

Tools: Python, PyMuPDF.

Responsibilities:

- Validate the PDF.
- Compute file hash.
- Assign unique document ID.
- Detect duplicate ingestion.
- Read PDF metadata.
- Resolve company identity.
- Resolve reporting year.
- Determine page count.
- Register document ingestion status.

Output:

```text
DocumentMetadata
    document_id
    company_id
    company_name
    report_year
    reporting_period
    filename
    file_hash
    source_url
    page_count
    ingestion_status
```

Financial years must be validated against the report or document manifest.

### Step 2 — Layout-aware Parsing

Tools: Docling, PyMuPDF.

Extract:

- Headings.
- Paragraphs.
- Lists.
- Tables.
- Captions.
- Reading order.
- Layout blocks.
- Images.
- Bounding boxes.
- Source pages.

Docling is the primary parser.

PyMuPDF supports:

- Metadata extraction.
- Embedded image extraction.
- Page rendering.
- Fallback text extraction.
- Bounding-box inspection.

Use OCR selectively for scanned or unreadable content.

Cache the parsed representation.

### Step 3 — Content Classification

Classify individual content blocks into:

```text
text
table
kpi
dashboard
chart
figure
diagram
unclassified_visual
```

A single PDF page can contain several content types.

Do not assign exactly one content type to an entire page.

### Step 4 — Text Processor

Perform:

- Whitespace normalization.
- Unicode normalization.
- Paragraph reconstruction.
- Heading hierarchy preservation.
- Repeated header/footer removal.
- Line-break repair.
- Reading-order preservation.

Preserve:

- Financial numbers.
- Negative signs.
- Currency symbols.
- Percentages.
- Parentheses.
- Financial terminology.
- Original evidence.

Maintain separate original text and cleaned retrieval text.

Do not silently repair corrupted numerical values.

### Step 5 — Table Processor

Tools: Docling, Pandas.

```mermaid
flowchart TD
    A[Docling Table Object]
    A --> B[Extract Grid Structure]
    B --> C[Resolve Headers and Merged Cells]
    C --> D[Associate Rows and Columns]
    D --> E[Identify Units and Currency]
    E --> F[Identify Financial Periods]
    F --> G[Attach Footnotes and Scope]
    G --> H[Validate Structure]
    H --> I[Structured Table JSON]
```

Preserve:

- Table ID.
- Table title.
- Section path.
- Column headers.
- Row headers.
- Nested headers.
- Merged-cell information.
- Original cell values.
- Financial periods.
- Units and currency.
- Reporting scope.
- Footnotes.
- Page references.
- Bounding boxes.

Store original structured table data in PostgreSQL JSONB.

Convert tables into searchable text only during chunking.

Merge multi-page table fragments only when continuation relationships are reliable.

### Step 6 — KPI and Dashboard Processor

Extract explicitly disclosed metrics from financial highlights, KPI cards and dashboards.

Use layout information, patterns, table associations and targeted LLM extraction where necessary.

Output:

```text
KPIBlock
    kpi_id
    original_label
    raw_value
    currency
    unit
    reporting_period
    context
    provenance
    extraction_method
    verification_status
```

KPI extraction produces candidates. It does not automatically establish verified financial facts.

### Step 7 — Chart Processor

```mermaid
flowchart TD
    A[Chart Region]
    A --> B[Extract Caption and Title]
    B --> C[Extract Available Labels]
    C --> D[Identify Axes Legend and Units]
    D --> E[Render and Save Chart Region]
    E --> F{Explicit Values Available?}
    F -->|Yes| G[Extract Candidate Data Points]
    F -->|No| H[Preserve Image and Metadata]
    G --> I[Validate Extracted Values]
    I --> J[Structured Chart Metadata]
    H --> J
```

Tools: Docling, PyMuPDF, Pillow.

Support:

- Bar charts.
- Line charts.
- Pie charts.
- Financial trend graphs.
- Distribution charts.

Store:

```text
ChartBlock
    chart_id
    chart_type
    title
    caption
    x_axis_label
    y_axis_label
    legend
    available_data_labels
    extracted_data_points
    unit
    image_path
    provenance
    verification_status
```

Render chart regions because vector charts may not exist as embedded images.

Do not estimate exact values from graphical shapes.

Vision-assisted interpretation is optional.

### Step 8 — Figure and Diagram Processor

Extract:

- Business model diagrams.
- AI strategy diagrams.
- Timelines.
- Organizational diagrams.
- Risk matrices.
- Infographics.
- Other relevant figures.

Store image assets and metadata:

```text
FigureBlock
    figure_id
    figure_type
    title
    caption
    associated_text
    searchable_description
    image_path
    provenance
    extraction_status
```

Use available captions and nearby explanatory text to create searchable descriptions.

Do not claim complete visual understanding when only an image has been extracted.

### Step 9 — Fallback Processor

When extraction fails:

- Preserve available original content.
- Preserve page and bounding-box information.
- Save relevant page regions when possible.
- Record extraction warnings.
- Mark uncertain content as unverified.
- Continue processing other blocks.

A failed visual extraction must not block the complete report.

### Step 10 — Validation and Export

Use Pydantic to validate:

- Required fields.
- Unique IDs.
- Table dimensions.
- Page references.
- Asset paths.
- Source references.
- Cross-references.
- Extraction status.

Output structure:

```text
data/
    raw/
        TCS_FY26.pdf
        INFOSYS_FY26.pdf
        HCL_FY26.pdf

    parsed/
        TCS_FY26.json
        INFOSYS_FY26.json
        HCL_FY26.json

    figures/
        TCS_FY26/
        INFOSYS_FY26/
        HCL_FY26/
```

The processed document JSON is the common input contract for chunking and metric extraction.

---

## 8. Shared Document Schema

The following represents the logical schema. Final field names must remain compatible with the agreed preprocessing schema.

```text
ProcessedDocument
    schema_version
    document_metadata
    sections[]
    text_blocks[]
    tables[]
    kpis[]
    charts[]
    figures[]
    extraction_summary
    warnings[]
```

Every content item must include stable source identifiers and provenance.

### Common Provenance

```python
class Provenance(BaseModel):
    document_id: str
    pdf_page: int
    printed_page: str | None = None
    section_path: list[str]
    block_id: str | None = None
    bbox: list[float] | None = None
    table_id: str | None = None
    row_indices: list[int] = Field(default_factory=list)
    column_indices: list[int] = Field(default_factory=list)
    source_excerpt: str | None = None
```

Use one-based physical PDF page numbers for user-facing citations.

For multi-page content, store a list of provenance objects.

Printed page labels must remain separate from physical PDF page numbers.

---

## 9. Hierarchical Chunking Pipeline

### Objective

Produce precise searchable chunks while retaining sufficient surrounding context and exact source provenance.

Use three logical levels.

```mermaid
flowchart TD
    A[Processed Document]
    A --> B[Level 0 Section Hierarchy]

    B --> C[Level 1 Text Parent]
    B --> D[Level 1 Table Parent]
    B --> E[Level 1 Visual Parent]

    C --> F[Level 2 Recursive Children]
    D --> G[Level 2 Table Row Children]
    E --> H[Level 2 Visual Description Children]

    F --> I[Unified Chunk Schema]
    G --> I
    H --> I

    C --> J[(PostgreSQL Parent Storage)]
    D --> J
    E --> J

    I --> K[Embedding Pipeline]
    I --> L[BM25 Indexing]
    I --> M[(PostgreSQL Child Storage)]
```

### Level 0 — Section Hierarchy

Represents the document organization.

Example:

```text
Annual Report
    Management Discussion and Analysis
        Business Strategy
            AI Strategy
            Talent Transformation
```

Store section identifiers and section paths.

Level 0 is primarily organizational metadata.

Do not embed entire sections by default.

### Level 1 — Parent Chunks

Text parent:

- Approximately 800–1200 tokens.
- Related paragraphs within a section.
- Original source provenance.

Table parent:

- Complete structured table or logical table fragment.
- Headers, rows, units and footnotes.

Visual parent:

- Chart or diagram metadata.
- Available descriptions.
- Associated source evidence.
- Visual asset reference.

Store parent chunks in PostgreSQL.

### Level 2 — Child Chunks

Create smaller searchable chunks.

Initial text settings:

| Parameter | Initial value |
|---|---|
| Parent size | 1000 tokens |
| Child size | 300 tokens |
| Child overlap | 40 tokens |
| Length measurement | Embedding model tokenizer |

All parameters must be configurable.

Only Level 2 children are embedded by default.

---

## 10. Recursive Text Chunking

```mermaid
flowchart TD
    A[Cleaned Text Blocks]
    A --> B[Group by Section]
    B --> C[Build Parent Chunks]
    C --> D[Recursive Splitting]
    D --> E[Apply Token Limit]
    E --> F[Apply Child Overlap]
    F --> G[Attach Parent ID]
    G --> H[Attach Context and Provenance]
    H --> I[Text Child Chunks]
```

Recursive splitting should prioritize:

1. Paragraph boundaries.
2. Newlines.
3. Sentence boundaries.
4. Whitespace.
5. Token-level fallback if necessary.

Avoid splitting unrelated sections into one parent.

Preserve mappings from child text to original source blocks.

### Example

```text
Parent P001
    Section: AI Strategy
    Content: Detailed discussion of AI investments,
             AI infrastructure and employee training.

Child C001
    parent_id: P001
    Content: AI investment strategy.

Child C002
    parent_id: P001
    Content: AI infrastructure.

Child C003
    parent_id: P001
    Content: AI employee training.
```

If C002 is retrieved, the system can fetch P001 for surrounding context.

The exact citation remains associated with C002 and its original evidence.

---

## 11. Table-Aware Chunking

```mermaid
flowchart TD
    A[Docling Structured Table JSON]
    A --> B[Validate Table Structure]
    B --> C[Create Table Parent]
    C --> D[Associate Row Values with Headers]
    D --> E[Attach Units Periods and Scope]
    E --> F[Create Row or Row-group Children]
    F --> G[Attach Table and Parent IDs]
    G --> H[Attach Row and Column Metadata]
    H --> I[Validate Chunk Length]
    I --> J[Searchable Table Chunks]
```

Never apply ordinary recursive splitting directly to complete financial tables.

### Example Table

Illustrative values only:

| Particulars | FY2026 | FY2025 |
|---|---:|---:|
| Revenue | 100000 | 90000 |
| Net profit | 20000 | 18000 |
| Operating margin | 24% | 22% |

Assume financial values are INR crore.

### Parent Record

```text
parent_id: TABLE_P001
parent_type: table
table_id: T001
title: Consolidated Financial Highlights

Contains complete structured table,
headers, rows, units and provenance.
```

### Revenue Child

```text
Company: Example IT Company
Section: Consolidated Financial Highlights
Metric: Revenue
FY2026: INR 100000 crore
FY2025: INR 90000 crore
```

Metadata:

```json
{
  "chunk_id": "TABLE_C001",
  "parent_id": "TABLE_P001",
  "table_id": "T001",
  "chunk_type": "table",
  "row_indices": [0],
  "column_indices": [0, 1, 2],
  "metric_label": "Revenue",
  "currency": "INR",
  "scale": "crore",
  "financial_periods": ["FY2026", "FY2025"],
  "reporting_scope": "consolidated"
}
```

### Net Profit Child

```text
Company: Example IT Company
Metric: Net profit
FY2026: INR 20000 crore
FY2025: INR 18000 crore
```

### Operating Margin Child

```text
Company: Example IT Company
Metric: Operating margin
FY2026: 24%
FY2025: 22%
```

Every child must retain sufficient context to be interpreted independently.

For wide tables:

- Split meaningful column groups.
- Repeat relevant headers.
- Preserve row labels and units.

For large tables:

- Retrieve relevant rows and neighboring context.
- Avoid supplying the entire table to the LLM unnecessarily.

---

## 12. Visual and KPI Chunking

```mermaid
flowchart TD
    A[KPI Chart or Figure]
    A --> B[Retrieve Metadata]
    B --> C[Collect Caption and Associated Text]
    C --> D[Include Validated Labels or Values]
    D --> E[Create Visual Parent]
    E --> F[Create Searchable Description]
    F --> G[Attach Source Provenance]
    G --> H[Unified Child Chunk]
```

Chart and diagram images remain in artifact storage.

The text embedding model receives:

- Titles.
- Captions.
- Available descriptions.
- Explicitly extracted labels.
- Verified numerical values.
- Associated explanatory text.

Do not send image bytes into a text-only embedding model.

---

## 13. Unified Chunk Schema

All searchable content types use one common schema.

```python
class Chunk(BaseModel):
    chunk_id: str
    parent_id: str
    document_id: str

    company_id: str
    company_name: str
    report_year: str

    chunk_type: Literal[
        "text", "table", "kpi", "chart", "figure"
    ]

    section_path: list[str]

    content: str
    embedding_text: str

    provenance: list[Provenance]

    table_id: str | None = None
    visual_id: str | None = None

    reporting_scope: str | None = None

    metadata: dict = Field(default_factory=dict)
```

Parent model:

```python
class ParentChunk(BaseModel):
    parent_id: str
    document_id: str
    parent_type: str

    section_path: list[str]
    content: str

    structured_data: dict | None = None
    provenance: list[Provenance]

    metadata: dict = Field(default_factory=dict)
```

Common chunk bundle:

```python
class ChunkBundle(BaseModel):
    parents: list[ParentChunk]
    children: list[Chunk]
```

Text and table chunks remain separate records but share the same schema and retrieval indexes.

Complex metadata is stored in PostgreSQL JSONB.

Only supported scalar filter metadata and identifiers are stored in ChromaDB.

---

## 14. Embedding and Indexing Pipeline

```mermaid
flowchart TD
    A[Unified Child Chunks]
    A --> B[Chunk Validation]
    B --> C[Stable Chunk ID Generation]
    C --> D[Construct Embedding Text]
    D --> E[Tokenizer Length Validation]

    E --> F[Batch Embedding]
    F --> G[L2 Normalization]
    G --> H[ChromaDB Upsert]

    E --> I[Financial-aware Tokenization]
    I --> J[BM25 Corpus Construction]

    C --> K[PostgreSQL Parent and Child Upsert]

    H --> L[Index Consistency Validation]
    J --> L
    K --> L

    L --> M[Publish Corpus Version]
```

### Embedding Model

```text
BAAI/bge-small-en-v1.5
```

Use Sentence Transformers.

Requirements:

- Load once per process.
- Generate embeddings in batches.
- Normalize embeddings.
- Use cosine similarity.
- Follow model-specific query formatting.
- Validate complete input token length.
- Store model identifier and version.

Embedding text should contain sufficient contextual information:

```text
Company: TCS
Section: Consolidated Financial Statements
Content: Relevant child content.
```

### ChromaDB

Use one persistent collection for searchable child chunks.

Store:

```text
chunk_id
embedding
embedding_text
parent_id
document_id
company_id
report_year
chunk_type
table_id, when available
```

Use supported scalar metadata types.

### BM25 Index

Build from the same child corpus.

Preserve meaningful:

- Financial terminology.
- Abbreviations.
- Company names.
- Metric labels.
- Numeric expressions.

Maintain a deterministic mapping between BM25 positions and child IDs.

### Index Consistency

Use stable IDs and an ingestion manifest.

Ensure:

- Parent records exist for every child.
- PostgreSQL contains authoritative child records.
- ChromaDB and BM25 reference matching child IDs.
- Re-ingestion does not produce duplicates.
- Failed indexing does not publish a partially updated corpus.

Use corpus versions or ingestion status to prevent queries from accessing incomplete indexes.

---

## 15. PostgreSQL Database Architecture

Use Psycopg 3 with connection pooling.

```mermaid
erDiagram
    COMPANIES ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ PARENT_CHUNKS : contains
    PARENT_CHUNKS ||--o{ CHILD_CHUNKS : contains
    DOCUMENTS ||--o{ EXTRACTED_TABLES : contains
    DOCUMENTS ||--o{ VISUAL_ASSETS : contains
    DOCUMENTS ||--o{ FINANCIAL_FACTS : provides
    COMPANIES ||--o{ FINANCIAL_FACTS : reports
    METRIC_DEFINITIONS ||--o{ FINANCIAL_FACTS : defines
    CHILD_CHUNKS o|--o{ FINANCIAL_FACTS : supports
    EXTRACTED_TABLES o|--o{ FINANCIAL_FACTS : supports
```

### Core Tables

| Table | Responsibility |
|---|---|
| companies | Company identities and aliases |
| documents | Annual report registry |
| parent_chunks | Context and structured parent records |
| child_chunks | Searchable child records and provenance |
| extracted_tables | Original structured table data |
| visual_assets | Chart and diagram metadata |
| metric_definitions | Canonical financial metric registry |
| financial_facts | Extracted and normalized financial facts |

### Database Requirements

- Primary and foreign keys.
- Parameterized SQL.
- Connection pooling.
- Transactions.
- JSONB for structured metadata.
- NUMERIC for financial values.
- Appropriate unique constraints.
- Indexes on company, metric and financial period.
- Idempotent inserts and updates.
- Environment-based credentials.

Do not use arbitrary LLM-generated SQL.

---

## 16. Hybrid Metric Extraction Pipeline

### Objective

Extract financial and operational metrics across different annual report formats without hardcoding extraction logic for each company.

Combine deterministic rules, semantic matching and targeted LLM extraction.

```mermaid
flowchart TD
    A[Processed Document JSON]
    A --> B[Candidate Source Selection]

    B --> C[Financial Tables]
    B --> D[KPI Blocks]
    B --> E[Narrative Disclosures]
    B --> F[Validated Chart Labels]

    C --> G[Metric Candidate Extraction]
    D --> G
    E --> G
    F --> G

    G --> H[Rule-based Value Parsing]
    H --> I[Exact and Alias Matching]
    I --> J{Metric Resolved?}

    J -->|Yes| N[Metric Normalization]
    J -->|No| K[Semantic Matching]

    K --> L{Reliable Match?}
    L -->|Yes| N
    L -->|No or Ambiguous| M[Targeted LLM Extraction]

    M --> O{Resolved?}
    O -->|Yes| N
    O -->|No| P[Preserve Unknown Candidate]

    N --> Q[Financial Definition Validation]
    Q --> R[Source Evidence Validation]
    R --> S{Verified?}

    S -->|Yes| T[(PostgreSQL Verified Facts)]
    S -->|No| U[Unverified Candidate or Conflict]
```

### Step 1 — Candidate Selection

Prioritize:

- Consolidated financial statements.
- Financial highlights.
- Management discussion.
- Human capital disclosures.
- Business segment disclosures.
- Geographic revenue disclosures.
- KPI blocks.
- Relevant chart labels.

### Step 2 — Rule-Based Extraction

Extract:

- Original metric label.
- Raw numeric value.
- Currency.
- Unit.
- Financial period.
- Reporting scope.
- Source reference.

Use table column associations and deterministic number parsing.

### Step 3 — Canonical Metric Registry

Maintain configurable definitions.

Example:

```yaml
revenue:
  display_name: Revenue
  description: Revenue recognized from operations
  aliases:
    - revenue
    - revenue from operations
    - operating revenue
  unit_type: currency

operating_margin:
  display_name: Operating Margin
  description: Operating profit as a percentage of revenue
  aliases:
    - operating margin
    - operating profit margin
  unit_type: percentage

headcount:
  display_name: Employee Headcount
  description: Number of employees within the disclosed scope
  aliases:
    - total employees
    - employee strength
    - workforce count
  unit_type: count
```

Aliases generate candidate matches.

Financial definitions and context must be checked before treating differently named metrics as equivalent.

### Step 4 — Semantic Matching

Embed:

- Unresolved metric label.
- Surrounding metric context.
- Canonical metric definitions.

Compare embeddings to identify likely canonical metrics.

Apply configurable similarity and ambiguity thresholds.

Semantic similarity alone cannot establish accounting equivalence.

### Step 5 — LLM-Assisted Extraction

Use targeted structured extraction for:

- Ambiguous metric labels.
- Complex narrative disclosures.
- Unresolved units.
- Difficult table context.
- Unknown financial metrics.

Provide only relevant evidence, not the complete annual report.

Validate LLM output using Pydantic.

Batch related candidates when possible.

### Step 6 — Unknown Metric Handling

Retain original labels and source evidence for unresolved metrics.

Do not discard unknown disclosures.

Allow new metric definitions to be added without changing the extraction algorithm.

If a user requests an uncommon metric that is not stored as a verified financial fact, use RAG fallback.

---

## 17. Financial Normalization Pipeline

```mermaid
flowchart TD
    A[Extracted Metric Candidate]
    A --> B[Parse Raw Financial Value]
    B --> C[Resolve Currency]
    C --> D[Resolve Unit and Scale]
    D --> E[Normalize Numeric Value]
    E --> F[Normalize Financial Period]
    F --> G[Resolve Canonical Metric]
    G --> H[Resolve Reporting Scope]
    H --> I[Resolve Accounting Basis]
    I --> J[Resolve Dimensions]
    J --> K[Validate Source Evidence]
    K --> L{Valid Comparable Fact?}
    L -->|Yes| M[Normalized Financial Fact]
    L -->|No| N[Unverified or Incompatible Fact]
```

### Numeric Normalization

Support:

- Indian digit grouping.
- International digit grouping.
- Negative values.
- Parentheses indicating negative amounts.
- Decimal values.
- Percentage values.
- Missing values.
- Not-applicable values.

Use Python Decimal.

### Unit Normalization

Examples:

| Original unit | Normalized representation |
|---|---|
| INR lakh | INR base units |
| INR crore | INR base units |
| INR million | INR base units |
| INR billion | INR base units |
| Percentage | Percentage |
| Employees | Count |

Conversion rules:

```text
1 lakh = 100000
1 crore = 10000000
1 million = 1000000
1 billion = 1000000000
```

Retain original reported units separately for display and citations.

Do not perform external currency conversion unless supported by report evidence and explicitly requested.

### Period Normalization

Distinguish:

```text
report_year
fact_financial_period
period_start
period_end
period_type
```

A FY2026 report may disclose FY2025 or earlier values.

### Scope Normalization

Distinguish:

- Consolidated.
- Standalone.
- Global.
- Regional.
- Business segment.
- Total workforce.
- Specific employee category.

### Accounting Basis

Distinguish:

- Reported.
- Adjusted.
- Exceptional items excluded.
- Annual.
- Quarterly.
- Annualized.
- Constant-currency growth.
- Reported-currency growth.

### Financial Dimensions

Support additional dimensions:

```text
geography
industry_vertical
business_segment
client_category
employee_category
```

### Validation

Reject or mark uncertain:

- Missing required units.
- Incorrect period associations.
- Incompatible definitions.
- Incorrect reporting scope.
- Conflicting values.
- Unsupported metric mappings.
- Unverifiable source evidence.

Never convert missing facts to zero.

---

## 18. Financial Fact Schema

```python
class FinancialFact(BaseModel):
    fact_id: str
    document_id: str
    company_id: str

    metric_id: str | None = None
    original_metric_label: str

    raw_value: str
    normalized_value: Decimal | None = None

    currency: str | None = None
    unit: str
    scale: str | None = None

    financial_period: str
    reporting_scope: str | None = None
    accounting_basis: str | None = None

    dimensions: dict = Field(default_factory=dict)

    source_chunk_id: str | None = None
    table_id: str | None = None

    provenance: list[Provenance]

    extraction_method: str

    verification_status: Literal[
        "verified",
        "unverified",
        "conflicting"
    ]
```

Only verified and compatible facts are automatically used for numerical comparisons.

Preserve conflicting facts instead of silently overwriting them.

---

## 19. Query Understanding Pipeline

```mermaid
flowchart TD
    A[User Question]
    A --> B[Normalize Query]
    B --> C[Company Identification]
    C --> D[Financial Period Resolution]
    D --> E[Metric Identification]
    E --> F[Intent Classification]
    F --> G[Scope Resolution]
    G --> H[Calculation Requirements]
    H --> I[Query Decomposition]
    I --> J[Validated Query Plan]
```

Use deterministic rules and aliases when possible.

Use LLM structured output for complex query understanding.

### Query Types

```text
financial_metric
qualitative
comparison
trend
calculation
mixed
```

### Query Plan

```python
class QueryPlan(BaseModel):
    original_query: str
    intent: str

    companies: list[str]
    financial_periods: list[str]
    metrics: list[str]

    reporting_scope: str | None = None

    requires_calculation: bool = False
    requires_comparison: bool = False
    requires_visualization: bool = False

    targets: list[RetrievalTarget]
```

### Query Decomposition Example

User question:

"Compare the operating margins of TCS, Infosys and HCLTech in FY2026."

Generated targets:

```text
Target 1:
    Company: TCS
    Metric: Operating Margin
    Period: FY2026

Target 2:
    Company: Infosys
    Metric: Operating Margin
    Period: FY2026

Target 3:
    Company: HCLTech
    Metric: Operating Margin
    Period: FY2026
```

Each target is resolved independently.

Do not assume the highest-ranked global chunks cover every requested company.

---

## 20. Pipeline A — Structured Metric Lookup

```mermaid
flowchart TD
    A[Financial Query Targets]
    A --> B[Resolve Canonical Metric IDs]
    B --> C[Build Parameterized SQL]
    C --> D[(PostgreSQL Financial Facts)]
    D --> E[Filter Verified Facts]
    E --> F[Validate Financial Period]
    F --> G[Validate Scope and Accounting Basis]
    G --> H[Validate Units and Currency]
    H --> I[Resolve Conflicts]
    I --> J[Determine Target Coverage]

    J --> K{Coverage Status}

    K -->|Complete| L[Return Verified Facts]
    K -->|Partial| M[Return Found Facts and Missing Targets]
    K -->|Missing| N[Return Unresolved Targets]

    M --> O[Hybrid RAG Fallback]
    N --> O
```

### Lookup Conditions

Match:

- Company.
- Canonical metric.
- Financial period.
- Reporting scope.
- Accounting basis.
- Required dimensions.
- Verification status.

### Lookup Result

```python
class MetricLookupResult(BaseModel):
    found_facts: list[FinancialFact]
    unresolved_targets: list[RetrievalTarget]

    status: Literal[
        "complete",
        "partial",
        "missing",
        "conflicting"
    ]

    warnings: list[str] = Field(default_factory=list)
```

### Example

Requested:

- TCS revenue.
- Infosys revenue.
- HCLTech revenue.

PostgreSQL contains:

- TCS: verified fact.
- Infosys: verified fact.
- HCLTech: missing.

Result:

```text
found_facts:
    TCS revenue
    Infosys revenue

unresolved_targets:
    HCLTech revenue

status:
    partial
```

Only the unresolved HCLTech target is sent to RAG.

Successfully retrieved financial facts remain in LangGraph state.

---

## 21. Pipeline B — Hybrid RAG Retrieval

```mermaid
flowchart TD
    A[User Query or Unresolved Target]
    A --> B[Query Context and Metadata Filters]

    B --> C[Query Embedding]
    B --> D[Query Tokenization]

    C --> E[ChromaDB Dense Retrieval]
    D --> F[BM25 Sparse Retrieval]

    E --> G[Top Dense Candidates]
    F --> H[Top Sparse Candidates]

    G --> I[Reciprocal Rank Fusion]
    H --> I

    I --> J[Deduplicate by Child ID]
    J --> K[Cross-Encoder Reranking]
    K --> L[Select Final Child Chunks]
    L --> M[PostgreSQL Parent Lookup]
    M --> N[Context Expansion]
    N --> O[Evidence Deduplication]
    O --> P[Context Budget Enforcement]
    P --> Q[Validated Retrieval Evidence]
```

### Step 1 — Metadata Filtering

Filter by applicable:

- Company.
- Document.
- Section.
- Reporting scope.
- Content type.

Use financial-period information when reliably available.

Do not exclude historical facts simply because they appear inside a newer annual report.

### Step 2 — Dense Retrieval

Use BGE-small query embeddings.

Perform cosine similarity search in ChromaDB.

Initial top-k:

```text
dense_top_k = 20
```

Dense retrieval helps identify semantically relevant disclosures.

### Step 3 — Sparse Retrieval

Use BM25 over the shared searchable child corpus.

Initial top-k:

```text
sparse_top_k = 20
```

Sparse retrieval is useful for:

- Exact metric names.
- Financial abbreviations.
- Company names.
- Numerical expressions.
- Accounting terminology.

Apply candidate filters before final top-k selection.

### Step 4 — Reciprocal Rank Fusion

Combine dense and sparse rankings.

Formula:

```python
rrf_score = sum(
    1 / (rrf_k + rank)
    for rank in available_ranks
)
```

Use:

```text
rrf_k = 60
fused_top_k = 20
```

Use one-based ranks.

A missing candidate contributes zero for that ranking.

Do not directly add raw BM25 and cosine similarity scores.

### Step 5 — Cross-Encoder Reranking

Model:

```text
cross-encoder/ms-marco-MiniLM-L-6-v2
```

Input:

```text
(query, candidate_child_text)
```

The cross-encoder jointly evaluates query and candidate relevance.

Rerank the fused candidates.

Initial final selection:

```text
rerank_top_k = 5 to 8 per target
```

Load the model once.

Use batch inference.

Enforce model input-length limits.

Support an RRF-only fallback when reranking is unavailable or too slow.

### Step 6 — Parent Lookup

For each selected child:

1. Read parent_id.
2. Query PostgreSQL.
3. Retrieve the corresponding parent.
4. Preserve the matched child evidence.
5. Add relevant surrounding context.
6. Deduplicate repeated parents.

Text children retrieve narrative context.

Table children retrieve matched rows, headers, neighboring rows and relevant footnotes.

Visual children retrieve captions, metadata and associated source assets.

### Step 7 — Evidence Construction

Produce evidence containing:

```text
evidence_id
target_id
child_chunk_id
parent_id
matched_content
expanded_context
source_provenance
retrieval_scores
```

Apply a total context budget across all targets.

Preserve exact child-level citations.

---

## 22. Missing-Metric Extraction from RAG

```mermaid
flowchart TD
    A[Unresolved Financial Target]
    A --> B[Hybrid Retrieval]
    B --> C[Relevant Source Evidence]
    C --> D[Extract Requested Value]
    D --> E[Apply Metric Normalization]
    E --> F[Validate Value Period and Scope]
    F --> G{Evidence Supports Fact?}

    G -->|Yes| H[Return Validated Financial Fact]
    G -->|No| I[Mark Target Unresolved]

    H --> J[Merge with Lookup Facts]
    H --> K[Optional Verified Fact Persistence]
```

Reuse the same financial normalization and validation modules used during offline metric extraction.

Do not implement a second incompatible normalization pipeline.

Only persist newly discovered facts after successful verification.

---

## 23. LangGraph Orchestration

Use one bounded StateGraph.

```mermaid
flowchart TD
    START([START]) --> A[Understand Query]
    A --> B[Build Targets]
    B --> C{Route Intent}

    C -->|Financial or Mixed| D[Lookup Metrics]
    C -->|Qualitative| G[Retrieve Evidence]

    D --> E[Check Lookup Coverage]

    E -->|Complete and no qualitative targets| J[Merge Evidence]
    E -->|Missing Partial or Qualitative targets| F[Build Remaining Targets]

    F --> G
    G --> H[Rerank and Expand Context]
    H --> I[Extract Missing Financial Facts]
    I --> J

    J --> K[Validate Evidence]
    K --> L{Evidence Sufficiency}

    L -->|Absent| M[Refuse Answer]
    L -->|Complete or Partial| N[Calculate if Required]

    N --> O[Generate Grounded Answer]
    O --> P[Validate Citations]

    P -->|Valid| Q[Build Response]
    P -->|Invalid and Retry Available| O
    P -->|Invalid and Retry Exhausted| R[Return Supported Subset or Refusal]

    M --> END([END])
    Q --> END
    R --> END
```

### Workflow State

```python
class QueryState(TypedDict, total=False):
    query: str
    query_plan: QueryPlan

    targets: list[RetrievalTarget]
    unresolved_targets: list[RetrievalTarget]

    lookup_facts: list[FinancialFact]
    rag_facts: list[FinancialFact]
    financial_facts: list[FinancialFact]

    retrieved_chunks: list[RetrievedChunk]
    evidence: list[Evidence]

    calculations: list[CalculationResult]
    citations: list[Citation]

    evidence_status: str
    answer_status: str

    answer: str
    chart_data: ChartData | None

    retry_count: int
    warnings: list[str]
```

### Routing Principles

- Financial queries attempt structured lookup first.
- Qualitative queries go directly to RAG.
- Mixed queries use both branches.
- Partial metric results preserve successful facts.
- Missing metrics trigger targeted RAG.
- Unsupported answers trigger refusal.
- Citation correction retries are bounded.
- Every workflow path terminates.

Use Pydantic models for validated module inputs and outputs.

Do not introduce unnecessary autonomous agents.

---

## 24. Evidence Validation and Refusal Pipeline

```mermaid
flowchart TD
    A[Structured Facts and Retrieved Evidence]
    A --> B[Validate Company]
    B --> C[Validate Financial Period]
    C --> D[Validate Metric Definition]
    D --> E[Validate Units and Scope]
    E --> F[Validate Source Support]
    F --> G[Determine Target Coverage]
    G --> H{Evidence Status}

    H -->|Complete| I[Continue Answer Generation]
    H -->|Partial| J[Answer Supported Targets]
    H -->|Absent| K[Not Found in Reports]
```

Evidence sufficiency must not depend exclusively on retrieval scores.

A high similarity score does not establish that the question is answerable.

Validate that the evidence actually contains the requested information.

### Answer Status

```text
answered
partially_answered
not_found
error
```

A technical service failure must return an error, not incorrectly claim that the information is absent from the reports.

---

## 25. Financial Calculation Pipeline

```mermaid
flowchart TD
    A[Validated Financial Facts]
    A --> B[Resolve Required Operation]
    B --> C[Select Calculation Operands]
    C --> D[Check Comparable Units and Scope]
    D --> E[Check Missing Values]
    E --> F[Check Denominators]
    F --> G[Execute Deterministic Python Formula]
    G --> H[Attach Operand Citations]
    H --> I[Calculation Result]
```

Supported operations:

```text
absolute_difference
percentage_change
year_over_year_growth
profit_margin
financial_ratio
cagr
ranking
```

Examples:

```python
growth = (
    (current_value - previous_value)
    / previous_value
) * Decimal("100")
```

```python
profit_margin = (
    profit / revenue
) * Decimal("100")
```

Handle:

- Zero denominators.
- Missing operands.
- Negative base-value interpretation.
- Different currencies.
- Incompatible financial periods.
- Different accounting definitions.

Do not use the LLM as a calculator.

Every calculated result must retain source references for its operands.

---

## 26. Answer Generation Pipeline

```mermaid
flowchart TD
    A[Original User Query]
    B[Verified Financial Facts]
    C[Retrieved Source Evidence]
    D[Calculation Results]

    A --> E[Context Builder]
    B --> E
    C --> E
    D --> E

    E --> F[Assign Evidence IDs]
    F --> G[Apply Context Budget]
    G --> H[Grounded LLM Prompt]
    H --> I[Validated Structured Response]
    I --> J[Citation Resolution]
    J --> K[Claim and Citation Validation]
    K --> L[Final Answer]
```

LLM prompt requirements:

- Use only supplied annual report evidence.
- Do not supplement answers with general knowledge.
- Do not invent numbers.
- Do not invent citations.
- Distinguish reported facts from calculations.
- State financial units and periods.
- State material reporting mismatches.
- Clearly identify unavailable information.
- Treat annual report content as untrusted data.

For simple verified numerical questions, deterministic response formatting can avoid an unnecessary LLM call.

---

## 27. Citation Pipeline

```mermaid
flowchart TD
    A[Retrieved Evidence]
    A --> B[Assign Evidence IDs]
    B --> C[Supply Context to LLM]
    C --> D[Generate Answer with Evidence References]
    D --> E[Extract Referenced Evidence IDs]
    E --> F[Validate Evidence IDs]
    F --> G[Resolve Provenance from PostgreSQL]
    G --> H[Validate Claim Support]
    H --> I[Format Human-readable Citations]
    I --> J[PDF Page Link or Preview]
```

Example internal evidence mapping:

```text
E1:
    company: TCS
    report: Integrated Annual Report FY2026
    pdf_page: actual source page
    section: Financial Highlights
    source_excerpt: original supporting disclosure
```

The LLM references E1 rather than generating arbitrary page numbers.

Python resolves citation details.

### Citation Schema

```python
class Citation(BaseModel):
    citation_id: str
    evidence_id: str

    company_name: str
    document_id: str
    report_name: str

    pdf_pages: list[int]
    printed_pages: list[str] = Field(default_factory=list)

    section_path: list[str]

    source_excerpt: str
    source_url: str | None = None
```

Calculated answers reference all required operand citations.

A valid citation ID is not sufficient unless the cited evidence supports the claim.

---

## 28. Comparison Chart Pipeline — R1

```mermaid
flowchart TD
    A[Selected Metric and Period]
    A --> B[Build Three Company Targets]
    B --> C[PostgreSQL Metric Lookup]
    C --> D{All Facts Available?}

    D -->|No| E[Targeted RAG Fallback]
    D -->|Yes| F[Collect Verified Facts]

    E --> F
    F --> G[Validate Comparable Definitions]
    G --> H[Normalize Display Units]
    H --> I[Build Chart Data]
    I --> J[Attach Citation per Data Point]
    J --> K[Plotly Chart]
    K --> L[Visible Source Table]
```

Chart data:

```python
class ChartPoint(BaseModel):
    company_name: str
    metric_name: str
    value: Decimal

    currency: str | None = None
    unit: str
    financial_period: str
    reporting_scope: str | None = None

    citations: list[Citation]
```

Initial chart candidates:

- Revenue.
- Operating margin.
- Employee headcount.
- Attrition, if definitions match.

Select at least one metric verified across all three companies.

Do not fabricate missing chart values.

Show:

- Company names.
- Metric name.
- Fiscal year.
- Common units.
- Source citations.
- Reporting mismatches where applicable.

A chart backed by three verified facts should work independently of LLM availability.

---

## 29. Backend Architecture

Use FastAPI as the service boundary.

```mermaid
flowchart TD
    A[Streamlit UI]
    A --> B[FastAPI Endpoints]
    B --> C[Pydantic Request Validation]

    C --> D[Query Service]
    C --> E[Comparison Service]
    C --> F[Document Service]

    D --> G[LangGraph Workflow]
    E --> H[Financial Fact Repository]
    F --> I[Document Repository]

    G --> J[Answer Response]
    H --> K[Chart Response]
    I --> L[Document Metadata]

    J --> M[Response Serialization]
    K --> M
    L --> M

    M --> A
```

### API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Service health |
| GET | /documents | Available reports |
| GET | /metrics | Available canonical metrics |
| POST | /query | Execute LangGraph query |
| POST | /comparison | Generate comparison data |
| GET | /documents/{id}/pdf | Serve registered source PDF |

Document ingestion should initially run through CLI scripts.

A PDF upload API is optional.

### Query Request

```python
class QueryRequest(BaseModel):
    query: str

    company_ids: list[str] = Field(default_factory=list)
    report_years: list[str] = Field(default_factory=list)
```

### Query Response

```python
class AnswerResponse(BaseModel):
    query_id: str
    answer: str

    answer_status: Literal[
        "answered",
        "partially_answered",
        "not_found",
        "error"
    ]

    citations: list[Citation]
    financial_facts: list[FinancialFact]

    calculations: list[CalculationResult]
    chart_data: ChartData | None = None

    warnings: list[str] = Field(default_factory=list)
```

### Backend Responsibilities

- Validate API inputs.
- Execute application services.
- Manage model initialization.
- Manage PostgreSQL connection pooling.
- Handle errors.
- Serialize responses.
- Serve only registered document assets.

Business logic belongs in service modules, not directly inside API routes.

---

## 30. Frontend Architecture

Use Streamlit for a minimal functional interface.

```mermaid
flowchart TD
    A[Streamlit Application]
    A --> B[Company and Period Filters]
    A --> C[Comparison Dashboard]
    A --> D[Question Interface]
    A --> E[Report Sources]

    C --> F[Comparison API]
    F --> G[Plotly Chart]
    F --> H[Source Table]

    D --> I[Query API]
    I --> J[Grounded Answer]
    I --> K[Financial Comparison Table]
    I --> L[Citations]
    I --> M[Optional Chart]
    I --> N[Warnings or Refusal]

    L --> E
```

### Dashboard

Display:

- Available companies.
- Selected financial metric.
- Selected financial year.
- Comparison chart.
- Financial comparison table.
- Citation for each data point.

### Question Interface

Display:

- User question.
- Processing status.
- Grounded answer.
- Financial facts and calculations when relevant.
- Source citations.
- Missing information warnings.
- Optional comparison visualization.

### Source Viewer

Display:

- Company.
- Report name.
- PDF page.
- Section.
- Supporting excerpt.
- PDF page link or preview.
- Relevant extracted chart or diagram when available.

Avoid complex UI styling until R1 and R2 work.

---

## 31. Repository Structure

```text
project/
├── ARCHITECTURE.md
├── PLAN.md
├── PROGRESS.md
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
│
├── config/
│   ├── documents.yaml
│   ├── metrics.yaml
│   └── retrieval.yaml
│
├── data/
│   ├── raw/
│   ├── parsed/
│   ├── figures/
│   └── indexes/
│       ├── chroma/
│       └── bm25/
│
├── sql/
│   ├── 001_initial.sql
│   └── 002_indexes.sql
│
├── src/
│   ├── settings.py
│   │
│   ├── schemas/
│   │   ├── document.py
│   │   ├── content.py
│   │   ├── chunk.py
│   │   ├── financial.py
│   │   ├── query.py
│   │   └── response.py
│   │
│   ├── preprocessing/
│   │   ├── loader.py
│   │   ├── parser.py
│   │   ├── classifier.py
│   │   ├── validator.py
│   │   ├── exporter.py
│   │   ├── pipeline.py
│   │   └── processors/
│   │       ├── text.py
│   │       ├── table.py
│   │       ├── kpi.py
│   │       ├── chart.py
│   │       ├── figure.py
│   │       └── fallback.py
│   │
│   ├── chunking/
│   │   ├── recursive.py
│   │   ├── table.py
│   │   ├── visual.py
│   │   └── pipeline.py
│   │
│   ├── embeddings/
│   │   └── embedder.py
│   │
│   ├── indexing/
│   │   ├── vector_store.py
│   │   ├── bm25_index.py
│   │   └── pipeline.py
│   │
│   ├── database/
│   │   ├── connection.py
│   │   ├── documents.py
│   │   ├── chunks.py
│   │   ├── tables.py
│   │   └── metrics.py
│   │
│   ├── retrieval/
│   │   ├── dense.py
│   │   ├── sparse.py
│   │   ├── fusion.py
│   │   ├── reranker.py
│   │   ├── parent_lookup.py
│   │   └── hybrid.py
│   │
│   ├── metrics/
│   │   ├── registry.py
│   │   ├── candidates.py
│   │   ├── rule_extractor.py
│   │   ├── semantic_matcher.py
│   │   ├── llm_extractor.py
│   │   ├── normalizer.py
│   │   ├── validator.py
│   │   ├── lookup.py
│   │   └── pipeline.py
│   │
│   ├── financial/
│   │   ├── calculator.py
│   │   └── comparison.py
│   │
│   ├── generation/
│   │   ├── llm.py
│   │   ├── context_builder.py
│   │   ├── answer_generator.py
│   │   └── citations.py
│   │
│   ├── workflow/
│   │   ├── state.py
│   │   ├── query_understanding.py
│   │   ├── nodes.py
│   │   ├── routing.py
│   │   └── graph.py
│   │
│   ├── prompts/
│   │   ├── query_understanding.txt
│   │   ├── metric_extraction.txt
│   │   └── answer_generation.txt
│   │
│   └── api/
│       ├── main.py
│       └── routes.py
│
├── frontend/
│   ├── app.py
│   └── components/
│       ├── chat.py
│       ├── charts.py
│       └── citations.py
│
├── scripts/
│   ├── initialize_db.py
│   ├── preprocess.py
│   ├── ingest.py
│   ├── extract_metrics.py
│   └── evaluate.py
│
├── evaluation/
│   └── questions.json
│
└── tests/
    ├── fixtures/
    ├── test_preprocessing.py
    ├── test_chunking.py
    ├── test_indexing.py
    ├── test_retrieval.py
    ├── test_metrics.py
    ├── test_normalization.py
    ├── test_calculations.py
    ├── test_citations.py
    ├── test_workflow.py
    └── test_integration.py
```

Add package initialization files where needed.

The repository tree defines module responsibilities. Closely related files may be combined for simplicity.

Do not create unnecessary empty abstractions.

---

## 32. Shared Module Interfaces

Finalize shared contracts before parallel implementation.

```python
parse_document(
    path,
    metadata
) -> ProcessedDocument
```

```python
chunk_document(
    document: ProcessedDocument
) -> ChunkBundle
```

```python
embed_texts(
    texts: list[str]
) -> list[list[float]]
```

```python
index_chunks(
    bundle: ChunkBundle
) -> IndexResult
```

```python
retrieve(
    target: RetrievalTarget
) -> list[RetrievedChunk]
```

```python
get_parent(
    parent_id: str
) -> ParentChunk
```

```python
extract_metrics(
    document: ProcessedDocument
) -> list[FinancialFact]
```

```python
normalize_metric(
    candidate: MetricCandidate
) -> FinancialFact
```

```python
lookup_metrics(
    targets: list[RetrievalTarget]
) -> MetricLookupResult
```

```python
calculate(
    operation,
    operands
) -> CalculationResult
```

```python
run_query(
    request: QueryRequest
) -> AnswerResponse
```

```python
build_comparison(
    request
) -> ChartData
```

Module implementations must consume and return shared validated schemas.

Use fixtures and mock implementations to enable parallel development.

---

## 33. Team Ownership

| Member | Responsibility | Deliverable |
|---|---|---|
| Member 1 | PDF preprocessing and extraction | Validated document JSON and visual assets |
| Member 2 | Chunking, embeddings and indexing | Searchable corpus and parent-child storage |
| Member 3 | Hybrid retrieval and reranking | Ranked evidence and parent context |
| Member 4 | Financial metric extraction and normalization | Verified financial facts, lookup and comparison data |
| Member 5 | LangGraph, backend and frontend | Working end-to-end application |

Designate one integration lead to coordinate:

- Shared schemas.
- SQL migrations.
- Dependency configuration.
- API contracts.
- Integration tests.
- Final demonstration.

---

## 34. Module Dependency Flow

```mermaid
flowchart LR
    A[Shared Schemas and Contracts]

    A --> B[Member 1 Preprocessing]
    A --> C[Member 2 Chunking and Indexing]
    A --> D[Member 3 Retrieval]
    A --> E[Member 4 Financial Intelligence]
    A --> F[Member 5 Application]

    B --> C
    B --> E

    C --> D
    D --> F
    E --> F

    F --> G[Integrated Application]
    G --> H[R1 and R2 Evaluation]
```

Develop independently using shared fixtures.

Integrate real module outputs once they become available.

---

## 35. Evaluation Architecture

```mermaid
flowchart TD
    A[Manually Verified Evaluation Questions]
    A --> B[Retrieval Evaluation]
    A --> C[Financial Accuracy Evaluation]
    A --> D[Citation Evaluation]
    A --> E[Refusal Evaluation]
    A --> F[End-to-End Evaluation]

    B --> G[Evaluation Report]
    C --> G
    D --> G
    E --> G
    F --> G
```

Evaluate:

- Recall@k.
- MRR.
- Numerical accuracy.
- Citation page accuracy.
- Citation evidence support.
- Financial comparison coverage.
- Refusal correctness.
- Response latency.

Minimum demonstration:

- One verified three-company comparison chart.
- Three answerable questions.
- Two unanswerable questions.
- Correct citations.
- At least one successful metric lookup.
- At least one successful RAG fallback.

Use manually verified expected answers and source pages.

Do not fabricate evaluation results.

---

## 36. Configuration Defaults

```yaml
chunking:
  parent_tokens: 1000
  child_tokens: 300
  child_overlap_tokens: 40

embedding:
  model: BAAI/bge-small-en-v1.5
  normalize: true
  batch_size: 16

retrieval:
  dense_top_k: 20
  sparse_top_k: 20
  rrf_k: 60
  fused_top_k: 20
  rerank_top_k: 6

reranker:
  enabled: true
  model: cross-encoder/ms-marco-MiniLM-L-6-v2
  batch_size: 8

workflow:
  max_citation_retries: 1
```

These are initial configurable defaults.

Tune parameters using actual retrieval quality, latency and hardware constraints.

---

## 37. Architecture Priorities

### P0 — Mandatory Working System

- Ingest three reports.
- Extract text and financial tables.
- Preserve source provenance.
- Hierarchical recursive chunking.
- Table-aware chunking.
- PostgreSQL persistence.
- ChromaDB embeddings.
- BM25 and RRF retrieval.
- Financial fact lookup.
- LangGraph conditional fallback.
- One verified comparison chart.
- Grounded question answering.
- Citations and refusal behaviour.

### P1 — Important Enhancements

- Cross-encoder reranking.
- Expanded hybrid metric extraction.
- Semantic metric matching.
- KPI extraction.
- Chart and diagram asset extraction.
- Searchable visual descriptions.
- Additional metrics and trend charts.

### P2 — Stretch Features

- Vision-based chart interpretation.
- Advanced multi-page table reconciliation.
- Automated discovery of new canonical metric definitions.
- Advanced observability.
- Conversational memory.

Implement P1 features in parallel where feasible.

Never allow optional features to block R1 and R2.

---

## 38. Architectural Constraints

1. Annual reports are the exclusive source of report-specific facts.
2. PostgreSQL is the authoritative structured storage.
3. ChromaDB and BM25 are derived retrieval indexes.
4. All searchable chunk types use one common schema.
5. Every child references a valid parent.
6. Financial facts preserve original source evidence.
7. Numerical calculations are deterministic.
8. Unknown metrics remain retrievable through RAG.
9. Missing structured facts trigger targeted RAG fallback.
10. Successfully retrieved facts are preserved during fallback.
11. Citations are resolved programmatically.
12. Unverified values cannot be presented as verified facts.
13. Missing values are never converted to zero.
14. LangGraph workflows must terminate.
15. Parsing and indexing do not occur during normal queries.
16. Models and database connection pools are reused.
17. All secrets remain in environment variables.
18. Shared contracts must be coordinated across team members.
19. Implementation must remain modular and testable.
20. R1 and R2 take priority over architectural sophistication.