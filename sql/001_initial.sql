CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY CHECK (length(document_id) > 0),
    company_id TEXT NOT NULL CHECK (company_id IN ('tcs', 'infosys', 'hcltech')),
    company_name TEXT NOT NULL CHECK (length(company_name) > 0),
    report_title TEXT NOT NULL CHECK (length(report_title) > 0),
    report_year TEXT NOT NULL CHECK (length(report_year) > 0),
    reporting_period_start DATE NOT NULL,
    reporting_period_end DATE NOT NULL,
    original_filename TEXT NOT NULL,
    source_url TEXT NOT NULL,
    local_file_path TEXT NOT NULL,
    file_sha256 CHAR(64) NOT NULL UNIQUE CHECK (file_sha256 ~ '^[0-9a-f]{64}$'),
    page_count INTEGER NOT NULL CHECK (page_count > 0),
    parser_name TEXT NOT NULL,
    parser_version TEXT NOT NULL,
    parser_config_hash TEXT NOT NULL,
    ingestion_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (ingestion_status IN ('pending', 'processing', 'complete', 'complete_with_warnings', 'failed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (reporting_period_end >= reporting_period_start)
);

CREATE TABLE IF NOT EXISTS parent_chunks (
    parent_id TEXT PRIMARY KEY CHECK (length(parent_id) > 0),
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    parent_type TEXT NOT NULL CHECK (parent_type IN ('text', 'table', 'visual')),
    section_id TEXT,
    content TEXT,
    structured_content JSONB,
    provenance JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (content IS NOT NULL OR structured_content IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS report_tables (
    table_id TEXT PRIMARY KEY CHECK (length(table_id) > 0),
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    parent_id TEXT REFERENCES parent_chunks(parent_id) ON DELETE SET NULL,
    title TEXT,
    caption TEXT,
    structured_table JSONB NOT NULL,
    reporting_scope TEXT NOT NULL DEFAULT 'unknown'
        CHECK (reporting_scope IN ('consolidated', 'standalone', 'segment', 'unknown')),
    page_start INTEGER NOT NULL CHECK (page_start > 0),
    page_end INTEGER NOT NULL CHECK (page_end >= page_start),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS child_chunks (
    chunk_id TEXT PRIMARY KEY CHECK (length(chunk_id) > 0),
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    parent_id TEXT NOT NULL REFERENCES parent_chunks(parent_id) ON DELETE CASCADE,
    company_id TEXT NOT NULL CHECK (company_id IN ('tcs', 'infosys', 'hcltech')),
    company_name TEXT NOT NULL,
    report_year TEXT NOT NULL,
    chunk_type TEXT NOT NULL CHECK (chunk_type IN ('text', 'table', 'visual')),
    section_id TEXT,
    section TEXT,
    content TEXT NOT NULL CHECK (length(content) > 0),
    embedding_text TEXT NOT NULL CHECK (length(embedding_text) > 0),
    page_start INTEGER NOT NULL CHECK (page_start > 0),
    page_end INTEGER NOT NULL CHECK (page_end >= page_start),
    table_id TEXT REFERENCES report_tables(table_id) ON DELETE SET NULL,
    reporting_scope TEXT CHECK (reporting_scope IN ('consolidated', 'standalone', 'segment', 'unknown')),
    provenance JSONB NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (chunk_type <> 'table' OR table_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS visual_assets (
    asset_id TEXT PRIMARY KEY CHECK (length(asset_id) > 0),
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    section_id TEXT,
    asset_type TEXT NOT NULL CHECK (asset_type IN ('chart', 'figure', 'diagram', 'fallback')),
    title TEXT,
    caption TEXT,
    available_labels JSONB NOT NULL DEFAULT '[]'::jsonb,
    asset_path TEXT NOT NULL,
    asset_sha256 CHAR(64) NOT NULL CHECK (asset_sha256 ~ '^[0-9a-f]{64}$'),
    interpretation_status TEXT NOT NULL
        CHECK (interpretation_status IN ('metadata_only', 'verified_labels', 'unverified')),
    provenance JSONB NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (document_id, asset_path)
);

CREATE TABLE IF NOT EXISTS metric_definitions (
    metric_id TEXT PRIMARY KEY CHECK (length(metric_id) > 0),
    canonical_name TEXT NOT NULL UNIQUE CHECK (length(canonical_name) > 0),
    aliases JSONB NOT NULL DEFAULT '[]'::jsonb,
    description TEXT,
    expected_currency TEXT,
    expected_unit TEXT,
    expected_scale TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS financial_facts (
    fact_id TEXT PRIMARY KEY CHECK (length(fact_id) > 0),
    metric_id TEXT NOT NULL REFERENCES metric_definitions(metric_id) ON DELETE RESTRICT,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    company_id TEXT NOT NULL CHECK (company_id IN ('tcs', 'infosys', 'hcltech')),
    source_chunk_id TEXT REFERENCES child_chunks(chunk_id) ON DELETE SET NULL,
    original_metric_label TEXT NOT NULL,
    original_value TEXT NOT NULL,
    normalized_value NUMERIC NOT NULL,
    currency TEXT,
    unit TEXT,
    scale TEXT,
    financial_period TEXT NOT NULL,
    period_start DATE,
    period_end DATE,
    reporting_scope TEXT NOT NULL
        CHECK (reporting_scope IN ('consolidated', 'standalone', 'segment', 'unknown')),
    accounting_basis TEXT,
    adjustment_basis TEXT,
    extraction_method TEXT NOT NULL DEFAULT 'rules',
    verification_status TEXT NOT NULL
        CHECK (verification_status IN ('candidate', 'verified', 'rejected')),
    provenance JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (period_end IS NULL OR period_start IS NULL OR period_end >= period_start)
);

CREATE TABLE IF NOT EXISTS metric_candidates (
    candidate_id TEXT PRIMARY KEY CHECK (length(candidate_id) > 0),
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    company_id TEXT NOT NULL CHECK (company_id IN ('tcs', 'infosys', 'hcltech')),
    metric_id TEXT REFERENCES metric_definitions(metric_id) ON DELETE SET NULL,
    source_kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    original_label TEXT NOT NULL,
    original_value TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    mapping_method TEXT NOT NULL CHECK (mapping_method IN ('alias', 'semantic', 'llm', 'unresolved')),
    resolution_status TEXT NOT NULL CHECK (resolution_status IN ('resolved', 'unresolved', 'rejected')),
    confidence NUMERIC NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    reason TEXT,
    candidate JSONB NOT NULL,
    provenance JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE financial_facts
    ADD COLUMN IF NOT EXISTS extraction_method TEXT NOT NULL DEFAULT 'rules';

CREATE INDEX IF NOT EXISTS idx_documents_company_year
    ON documents (company_id, report_year);
CREATE INDEX IF NOT EXISTS idx_documents_status
    ON documents (ingestion_status);
CREATE INDEX IF NOT EXISTS idx_parent_chunks_document_type
    ON parent_chunks (document_id, parent_type);
CREATE INDEX IF NOT EXISTS idx_child_chunks_parent
    ON child_chunks (parent_id);
CREATE INDEX IF NOT EXISTS idx_child_chunks_filters
    ON child_chunks (company_id, report_year, chunk_type, reporting_scope);
CREATE INDEX IF NOT EXISTS idx_report_tables_document
    ON report_tables (document_id);
CREATE INDEX IF NOT EXISTS idx_visual_assets_document_type
    ON visual_assets (document_id, asset_type);
CREATE INDEX IF NOT EXISTS idx_metric_definitions_aliases
    ON metric_definitions USING GIN (aliases);
CREATE INDEX IF NOT EXISTS idx_financial_facts_lookup
    ON financial_facts (company_id, metric_id, financial_period, reporting_scope, verification_status);
CREATE INDEX IF NOT EXISTS idx_financial_facts_document
    ON financial_facts (document_id);
CREATE INDEX IF NOT EXISTS idx_metric_candidates_document_status
    ON metric_candidates (document_id, resolution_status);
