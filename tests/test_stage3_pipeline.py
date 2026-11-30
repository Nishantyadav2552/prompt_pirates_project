from datetime import date

from src.chunking import build_chunk_bundle
from src.indexing.pipeline import index_chunk_bundle
from src.indexing.persistence import PostgresChunkPersistence
from src.schemas import (
    DocumentRecord,
    ExtractionSummary,
    ParsedDocument,
    ParsedTable,
    Provenance,
    Section,
    TableCell,
    TableColumn,
    TableRow,
    TextBlock,
)


def _parsed_document() -> ParsedDocument:
    source = Provenance(document_id="doc-stage3", pdf_page=3, printed_page="1")
    table_source = source.model_copy(update={"table_id": "table-revenue"})
    return ParsedDocument(
        document=DocumentRecord(
            document_id="doc-stage3",
            company_id="hcltech",
            company_name="HCLTech",
            report_title="Annual Report",
            report_year="FY2025",
            reporting_period_start=date(2024, 4, 1),
            reporting_period_end=date(2025, 3, 31),
            original_filename="hcltech.pdf",
            source_url="https://example.com/hcltech.pdf",
            local_file_path="data/raw/hcltech.pdf",
            file_sha256="a" * 64,
            page_count=10,
            parser_name="combined",
            parser_version="1",
            parser_config_hash="parser-config",
            ingestion_status="complete",
        ),
        sections=[Section(section_id="overview", title="Overview", level=1, reading_order=0, provenance=[source])],
        text_blocks=[TextBlock(block_id="text-1", block_type="paragraph", section_id="overview", reading_order=0, original_text="The report describes the business.", cleaned_text="The report describes the business.", extraction_method="pymupdf", provenance=[source])],
        tables=[ParsedTable(
            table_id="table-revenue", section_id="overview", title="Revenue", columns=[TableColumn(column_index=0, header_path=["Metric"]), TableColumn(column_index=1, header_path=["FY2025"], financial_period="FY2025")],
            rows=[TableRow(row_index=0, label_path=["Revenue"], cells=[TableCell(row_index=0, column_index=0, value_original="Revenue", provenance=[table_source]), TableCell(row_index=0, column_index=1, value_original="100", provenance=[table_source])])],
            reporting_scope="consolidated", financial_periods=["FY2025"], extraction_method="docling", verification_status="verified_structure", provenance=[table_source]
        )],
        extraction_summary=ExtractionSummary(status="complete", page_count=10),
    )


class _Repository:
    def __init__(self):
        self.parents = []
        self.children = []

    def insert_parents(self, values): self.parents = list(values)
    def insert_children(self, values): self.children = list(values)


class _Embedder:
    model_name = "fake-bge"

    def encode(self, texts): return [[float(len(text)), 1.0] for text in texts]


class _Index:
    collection_name = "test-chunks"

    def index(self, chunks, embeddings, *, replace_document):
        assert replace_document is True
        assert len(chunks) == len(embeddings)
        return len(chunks)


def test_unified_pipeline_preserves_relationships_and_indexes_every_child():
    bundle = build_chunk_bundle(_parsed_document())
    repository = _Repository()

    result = index_chunk_bundle(
        bundle,
        persistence=PostgresChunkPersistence(repository),
        embedder=_Embedder(),
        vector_index=_Index(),
    )

    assert {item.parent_type for item in bundle.parents} == {"text", "table"}
    assert {item.chunk_type for item in bundle.children} == {"text", "table"}
    assert all(child.parent_id in {parent.parent_id for parent in bundle.parents} for child in bundle.children)
    assert result.child_count == result.embedded_count == result.upserted_count
    assert len(repository.children) == result.child_count


def test_chunk_bundle_is_idempotent_for_unchanged_preprocessing_output():
    first = build_chunk_bundle(_parsed_document())
    second = build_chunk_bundle(_parsed_document())

    assert first.configuration_fingerprint == second.configuration_fingerprint
    assert [item.parent_id for item in first.parents] == [item.parent_id for item in second.parents]
    assert [item.chunk_id for item in first.children] == [item.chunk_id for item in second.children]
