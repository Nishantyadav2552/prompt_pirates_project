from datetime import date

from src.financial.catalog import MetricCatalog
from src.financial.extraction import extract_metric_candidates
from src.financial.pipeline import extract_financial_facts, persist_extraction
from src.schemas import (
    ChartBlock, ChartDataPoint, DocumentRecord, ExtractionSummary, KPIBlock,
    ParsedDocument, ParsedTable, Provenance, TableCell, TableColumn, TableRow, TextBlock,
)


def _document(company="tcs", value="12,000", scale="crore"):
    document_id = f"doc-{company}"
    source = Provenance(document_id=document_id, pdf_page=42, printed_page="40", source_excerpt=f"Revenue {value}")
    table = ParsedTable(
        table_id=f"table-{company}", title="Consolidated statement", caption=f"Amounts in INR {scale}",
        columns=[TableColumn(column_index=0, header_path=["Particulars"]), TableColumn(column_index=1, header_path=["Year ended", "31 March 2025"], financial_period="FY2025", currency="INR", unit="currency", scale=scale)],
        rows=[TableRow(row_index=0, label_path=["Revenue from operations"], cells=[TableCell(row_index=0, column_index=0, value_original="Revenue from operations", provenance=[source]), TableCell(row_index=0, column_index=1, value_original=value, provenance=[source])])],
        currency="INR", unit="currency", scale=scale, reporting_scope="consolidated", financial_periods=["FY2025"], extraction_method="docling", verification_status="verified_structure", provenance=[source],
    )
    return ParsedDocument(
        document=DocumentRecord(document_id=document_id, company_id=company, company_name=company.upper(), report_title="Annual Report", report_year="FY2025", reporting_period_start=date(2024,4,1), reporting_period_end=date(2025,3,31), original_filename=f"{company}.pdf", source_url=f"https://example.com/{company}.pdf", local_file_path=f"data/{company}.pdf", file_sha256="a"*64, page_count=100, parser_name="combined", parser_version="1", parser_config_hash="x", ingestion_status="complete"),
        tables=[table],
        kpis=[KPIBlock(kpi_id=f"kpi-{company}", original_label="Headcount", raw_value="250,000", unit="count", reporting_period="FY2025", context="Consolidated workforce", extraction_method="docling", verification_status="verified", provenance=[source])],
        text_blocks=[TextBlock(block_id=f"text-{company}", block_type="paragraph", reading_order=0, original_text="Attrition was 12.3% in FY2025.", cleaned_text="Attrition was 12.3% in FY2025.", extraction_method="pymupdf", provenance=[source])],
        charts=[ChartBlock(chart_id=f"chart-{company}", title="Operating margin", available_labels=["FY2025"], asset_path="chart.png", asset_sha256="b"*64, provenance=[source], data_points=[ChartDataPoint(label="FY2025", value_original="18.5%", verification_status="explicit_label")], unit="percent", interpretation_status="verified_labels")],
        extraction_summary=ExtractionSummary(status="complete", page_count=100),
    )


def test_extracts_multiple_evidence_types_but_verifies_structured_table_only():
    catalog = MetricCatalog.from_json()
    result = extract_financial_facts(_document(), catalog)

    revenue = next(item for item in result.facts if item.metric_id == "revenue")
    assert revenue.normalized_value == 12000
    assert revenue.scale == "crore"
    assert revenue.reporting_scope.value == "consolidated"
    assert revenue.verification_status == "verified"
    assert revenue.original_value == "12,000"
    assert revenue.provenance[0].pdf_page == 42
    assert {item.metric_id for item in result.facts} >= {"headcount", "attrition", "operating_margin"}
    assert all(item.verification_status == "candidate" for item in result.facts if item.metric_id != "revenue")


def test_unfamiliar_explicit_metric_is_preserved_unresolved_and_unverified_chart_values_ignored():
    document = _document()
    source = document.text_blocks[0].provenance
    document.text_blocks.append(TextBlock(block_id="unfamiliar", block_type="paragraph", reading_order=1, original_text="Quantum readiness index was 77 in FY2025.", cleaned_text="Quantum readiness index was 77 in FY2025.", extraction_method="pymupdf", provenance=source))
    document.charts[0].interpretation_status = "unverified"

    candidates = extract_metric_candidates(document, MetricCatalog.from_json())
    result = extract_financial_facts(document, MetricCatalog.from_json())

    assert any("Quantum readiness index" in item.original_label for item in candidates)
    assert any("Quantum readiness index" in item.candidate.original_label for item in result.unresolved_candidates)
    assert not any(item.extraction_method.startswith("verified_chart") for item in result.facts)


def test_different_report_scales_normalize_to_canonical_crore():
    infosys = extract_financial_facts(_document("infosys", "1,000", "million"), MetricCatalog.from_json())
    fact = next(item for item in infosys.facts if item.metric_id == "revenue")
    assert fact.normalized_value == 100 and fact.scale == "crore"


def test_persistence_keeps_resolved_and_unfamiliar_candidates():
    document = _document()
    source = document.text_blocks[0].provenance
    document.text_blocks.append(TextBlock(block_id="new-metric", block_type="paragraph", reading_order=2, original_text="Innovation quotient was 77 in FY2025.", cleaned_text="Innovation quotient was 77 in FY2025.", extraction_method="pymupdf", provenance=source))
    catalog = MetricCatalog.from_json()
    result = extract_financial_facts(document, catalog)

    class Repository:
        def __init__(self): self.definitions=[]; self.facts=[]; self.candidates=[]
        def upsert_definition(self, item): self.definitions.append(item)
        def insert_fact(self, item): self.facts.append(item)
        def upsert_candidate_resolution(self, item, status): self.candidates.append((item, status))

    repository = Repository()
    counts = persist_extraction(result, catalog, repository)

    assert counts == (len(catalog.definitions), len(result.facts), len(repository.candidates))
    assert {status for _, status in repository.candidates} >= {"resolved", "unresolved"}


def test_unverified_table_is_never_promoted_to_verified_fact():
    document = _document()
    document.tables[0].verification_status = "unverified"

    result = extract_financial_facts(document, MetricCatalog.from_json())
    revenue = next(item for item in result.facts if item.metric_id == "revenue")

    assert revenue.verification_status == "candidate"
    resolution = next(item for item in result.resolved_candidates if item.metric_id == "revenue")
    assert resolution.candidate.source_verification_status == "unverified"


def test_missing_currency_unit_or_scale_is_rejected_not_filled_from_definition():
    document = _document()
    table = document.tables[0]
    table.currency = None
    table.unit = None
    table.scale = None
    value_column = table.columns[1]
    value_column.currency = None
    value_column.unit = None
    value_column.scale = None

    result = extract_financial_facts(document, MetricCatalog.from_json())

    assert not any(item.metric_id == "revenue" for item in result.facts)
    rejection = next(
        item
        for item in result.rejected_candidates
        if item.metric_id == "revenue"
    )
    assert rejection.reason == "explicit source metadata is absent: currency, unit, scale"


def test_explicit_exceptional_item_phrases_preserve_adjustment_basis():
    document = _document()
    document.tables[0].caption = "Amounts excluding exceptional items, INR crore"

    result = extract_financial_facts(document, MetricCatalog.from_json())
    revenue = next(item for item in result.facts if item.metric_id == "revenue")

    assert revenue.adjustment_basis == "adjusted"
