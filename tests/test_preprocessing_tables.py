from datetime import date
from pathlib import Path

from src.preprocessing.docling_parser import DoclingParser
from src.preprocessing.models import DoclingParseResult, LoadedDocument
from src.preprocessing.tables import process_tables
from src.schemas import CompanyId, DocumentRecordInput, ReportingScope


def loaded_document(tmp_path: Path) -> LoadedDocument:
    path = tmp_path / "report.pdf"
    path.write_bytes(b"%PDF-1.7\n")
    return LoadedDocument(
        path=path,
        metadata=DocumentRecordInput(
            company_id=CompanyId.TCS,
            company_name="TCS",
            report_title="Annual Report",
            report_year="FY2026",
            reporting_period_start=date(2025, 4, 1),
            reporting_period_end=date(2026, 3, 31),
            original_filename="report.pdf",
            source_url="https://example.com/report.pdf",
            local_file_path=str(path),
        ),
        document_id="doc-1",
        file_sha256="a" * 64,
        page_count=3,
    )


class FakeDocument:
    def export_to_dict(self):
        return {"tables": []}


class FakeConversion:
    document = FakeDocument()


class CountingConverter:
    def __init__(self):
        self.calls = 0

    def convert(self, path, **kwargs):
        self.calls += 1
        return FakeConversion()


def test_docling_parser_caches_one_conversion(tmp_path):
    converter = CountingConverter()
    parser = DoclingParser(converter_factory=lambda: converter)
    loaded = loaded_document(tmp_path)

    first = parser.parse(loaded, [1, 2])
    second = parser.parse(loaded, [1, 2])

    assert first is second
    assert first.success
    assert converter.calls == 1


def test_docling_parser_fails_safely_when_converter_unavailable(tmp_path):
    def unavailable():
        raise ImportError("docling missing")

    result = DoclingParser(converter_factory=unavailable).parse(loaded_document(tmp_path))

    assert not result.success
    assert "docling missing" in (result.error or "")


def test_table_mapping_preserves_headers_values_dimensions_and_provenance():
    exported = {
        "tables": [
            {
                "id": "table-financials",
                "caption": "Consolidated revenue (₹ crore)",
                "footnotes": ["FY2026 includes reported values"],
                "prov": [{"page_no": 42, "bbox": {"l": 10, "t": 20, "r": 500, "b": 700}}],
                "data": {
                    "table_cells": [
                        {
                            "text": "Particulars",
                            "start_row_offset_idx": 0,
                            "end_row_offset_idx": 1,
                            "start_col_offset_idx": 0,
                            "end_col_offset_idx": 1,
                            "column_header": True,
                        },
                        {
                            "text": "FY2026",
                            "start_row_offset_idx": 0,
                            "end_row_offset_idx": 1,
                            "start_col_offset_idx": 1,
                            "end_col_offset_idx": 2,
                            "column_header": True,
                        },
                        {
                            "text": "Revenue from operations",
                            "start_row_offset_idx": 1,
                            "end_row_offset_idx": 2,
                            "start_col_offset_idx": 0,
                            "end_col_offset_idx": 1,
                            "row_header": True,
                        },
                        {
                            "text": "2,67,021",
                            "start_row_offset_idx": 1,
                            "end_row_offset_idx": 2,
                            "start_col_offset_idx": 1,
                            "end_col_offset_idx": 2,
                        },
                    ]
                },
            }
        ]
    }
    result = DoclingParseResult(
        document_id="doc-1",
        document=None,
        exported=exported,
        parser_version="test",
        parser_config_hash="config",
        success=True,
    )

    tables, warnings = process_tables(result)

    assert len(tables) == 1
    table = tables[0]
    assert table.table_id == "table-financials"
    assert table.reporting_scope == ReportingScope.CONSOLIDATED
    assert table.currency == "INR"
    assert table.scale == "crore"
    assert table.financial_periods == ["FY2026"]
    assert table.columns[1].header_path == ["FY2026"]
    assert table.rows[0].label_path == ["Revenue from operations"]
    assert table.rows[0].cells[1].value_original == "2,67,021"
    assert table.provenance[0].pdf_page == 42
    assert table.provenance[0].bbox is not None
    assert table.footnotes == ["FY2026 includes reported values"]
    assert not [warning for warning in warnings if "could not" in warning]


def test_table_without_headers_is_unverified_not_invented():
    result = DoclingParseResult(
        document_id="doc-1",
        document=None,
        exported={"tables": [{"rows": [["Revenue", "100"]], "prov": [{"page_no": 1}]}]},
        parser_version="test",
        parser_config_hash="config",
        success=True,
    )

    tables, warnings = process_tables(result)

    assert tables[0].verification_status == "unverified"
    assert tables[0].columns[0].header_path == [""]
    assert any("did not expose column headers" in warning for warning in warnings)
