from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.schemas import (
    BoundingBox,
    ChartBlock,
    Chunk,
    CompanyId,
    DocumentRecord,
    ExtractionSummary,
    FinancialFact,
    ParsedDocument,
    ParsedTable,
    Provenance,
    ReportingScope,
    TableCell,
    TableColumn,
    TableRow,
)


SHA256 = "a" * 64


def document() -> DocumentRecord:
    return DocumentRecord(
        document_id="doc-tcs-fy26",
        company_id=CompanyId.TCS,
        company_name="Tata Consultancy Services",
        report_title="Integrated Annual Report 2025-26",
        report_year="FY2026",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        original_filename="tcs-fy26.pdf",
        source_url="https://example.com/tcs-fy26.pdf",
        local_file_path="data/raw/tcs-fy26.pdf",
        file_sha256=SHA256,
        page_count=300,
        parser_name="docling",
        parser_version="test",
        parser_config_hash="config-v1",
    )


def provenance(page: int = 10) -> Provenance:
    return Provenance(
        document_id="doc-tcs-fy26",
        pdf_page=page,
        printed_page="8",
        bbox=BoundingBox(x0=10, y0=20, x1=200, y1=300),
        source_excerpt="Revenue from operations",
    )


def test_parsed_document_json_round_trip_preserves_visual_status():
    chart = ChartBlock(
        chart_id="chart-1",
        chart_type="bar",
        title="Revenue trend",
        available_labels=["FY2026"],
        asset_path="data/parsed/doc/assets/chart-1.png",
        asset_sha256="b" * 64,
        interpretation_status="unverified",
        provenance=[provenance()],
    )
    parsed = ParsedDocument(
        document=document(),
        charts=[chart],
        extraction_summary=ExtractionSummary(status="complete", page_count=300),
    )

    restored = ParsedDocument.model_validate_json(parsed.model_dump_json())

    assert restored == parsed
    assert restored.charts[0].interpretation_status == "unverified"


def test_parsed_document_rejects_provenance_outside_document():
    chart = ChartBlock(
        chart_id="chart-1",
        asset_path="data/parsed/doc/assets/chart-1.png",
        asset_sha256="b" * 64,
        interpretation_status="metadata_only",
        provenance=[provenance(page=301)],
    )
    with pytest.raises(ValidationError, match="exceeds document page count"):
        ParsedDocument(
            document=document(),
            charts=[chart],
            extraction_summary=ExtractionSummary(status="complete", page_count=300),
        )


def test_table_requires_defined_columns_and_preserves_source_value():
    table = ParsedTable(
        table_id="table-1",
        columns=[TableColumn(column_index=0, header_path=["FY2026"])],
        rows=[
            TableRow(
                row_index=0,
                label_path=["Revenue"],
                cells=[
                    TableCell(
                        row_index=0,
                        column_index=0,
                        value_original="(2,67,021)",
                        provenance=[provenance()],
                    )
                ],
            )
        ],
        currency="INR",
        unit="crore",
        reporting_scope=ReportingScope.CONSOLIDATED,
        financial_periods=["FY2026"],
        footnotes=["Reported value"],
        extraction_method="docling",
        verification_status="verified_structure",
        provenance=[provenance()],
    )

    assert table.rows[0].cells[0].value_original == "(2,67,021)"
    assert table.columns[0].header_path == ["FY2026"]


def test_financial_fact_decimal_round_trip():
    fact = FinancialFact(
        fact_id="fact-1",
        metric_id="revenue",
        document_id="doc-tcs-fy26",
        company_id=CompanyId.TCS,
        original_metric_label="Revenue from operations",
        original_value="2,67,021",
        normalized_value=Decimal("267021"),
        currency="INR",
        unit="crore",
        financial_period="FY2026",
        reporting_scope=ReportingScope.CONSOLIDATED,
        verification_status="verified",
        provenance=[provenance()],
    )

    restored = FinancialFact.model_validate_json(fact.model_dump_json())
    assert restored.normalized_value == Decimal("267021")


def test_table_chunk_requires_table_id():
    with pytest.raises(ValidationError, match="table chunks require table_id"):
        Chunk(
            chunk_id="chunk-1",
            document_id="doc-tcs-fy26",
            parent_id="parent-1",
            company_id=CompanyId.TCS,
            company_name="TCS",
            report_year="FY2026",
            chunk_type="table",
            content="Revenue FY2026 INR crore 267021",
            embedding_text="TCS revenue FY2026 INR crore 267021",
            page_start=10,
            page_end=10,
            provenance=[provenance()],
        )
