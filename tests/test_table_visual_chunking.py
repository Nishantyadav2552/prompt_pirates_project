from datetime import date

from src.chunking.config import ChunkingConfig
from src.chunking.table_visual import build_table_chunks, build_visual_chunks
from src.schemas import (
    ChartBlock,
    ChartDataPoint,
    DocumentRecord,
    ExtractionSummary,
    FigureBlock,
    ParsedDocument,
    ParsedTable,
    Provenance,
    Section,
    TableCell,
    TableColumn,
    TableRow,
)


def _source(document_id="doc-1", page=4, **changes):
    values = {"document_id": document_id, "pdf_page": page, **changes}
    return Provenance(**values)


def _document(**content):
    record = DocumentRecord(
        document_id="doc-1",
        company_id="infosys",
        company_name="Infosys Limited",
        report_title="Annual Report",
        report_year="FY2025",
        reporting_period_start=date(2024, 4, 1),
        reporting_period_end=date(2025, 3, 31),
        original_filename="report.pdf",
        source_url="https://example.com/report.pdf",
        local_file_path="report.pdf",
        file_sha256="a" * 64,
        page_count=20,
        parser_name="combined",
        parser_version="1",
        parser_config_hash="config",
        ingestion_status="complete",
    )
    return ParsedDocument(
        document=record,
        sections=[
            Section(
                section_id="financials",
                title="Consolidated financial statements",
                level=1,
                reading_order=0,
                provenance=[_source()],
            )
        ],
        extraction_summary=ExtractionSummary(status="complete", page_count=20),
        **content,
    )


def _table():
    columns = [
        TableColumn(column_index=0, header_path=["Particulars"]),
        TableColumn(
            column_index=1,
            header_path=["Year ended", "31 March 2025"],
            financial_period="FY2025",
            currency="INR",
            unit="crore",
        ),
    ]
    rows = []
    for index, (label, value) in enumerate((("Revenue", "₹ 10,000"), ("Profit", "(250)"))):
        provenance = _source(
            page=5,
            table_id="table-1",
            row_indices=[index],
            column_indices=[1],
            source_excerpt=value,
        )
        rows.append(
            TableRow(
                row_index=index,
                label_path=[label],
                cells=[
                    TableCell(
                        row_index=index,
                        column_index=0,
                        value_original=label,
                        provenance=[provenance.model_copy(update={"column_indices": [0]})],
                    ),
                    TableCell(
                        row_index=index,
                        column_index=1,
                        value_original=value,
                        provenance=[provenance],
                    ),
                ],
            )
        )
    return ParsedTable(
        table_id="table-1",
        section_id="financials",
        title="Statement of profit and loss",
        caption="Amounts in INR crore",
        columns=columns,
        rows=rows,
        currency="INR",
        unit="crore",
        scale="crore",
        reporting_scope="consolidated",
        financial_periods=["FY2025"],
        footnotes=["Figures in parentheses are negative."],
        extraction_method="docling",
        verification_status="verified_structure",
        provenance=[_source(page=5, table_id="table-1")],
    )


def test_table_parent_is_complete_and_children_repeat_context_and_evidence():
    parsed = _document(tables=[_table()])

    parents, children = build_table_chunks(
        parsed, ChunkingConfig(table_rows_per_child=1)
    )

    assert len(parents) == 1
    assert len(children) == 2
    assert parents[0].structured_content["rows"] == _table().model_dump(mode="json")["rows"]
    assert all(child.parent_id == parents[0].parent_id for child in children)
    assert children[0].metadata["row_indices"] == "0"
    assert children[0].metadata["column_indices"] == "0,1"
    assert children[0].table_id == "table-1"
    assert children[0].reporting_scope.value == "consolidated"
    assert "Year ended > 31 March 2025" in children[0].embedding_text
    assert "Financial periods: FY2025" in children[0].embedding_text
    assert "Unit: crore" in children[0].embedding_text
    assert "₹ 10,000" in children[0].embedding_text
    assert "Figures in parentheses are negative." in children[0].embedding_text
    assert children[0].page_start == children[0].page_end == 5


def test_table_chunk_ids_are_stable_for_idempotent_indexing():
    parsed = _document(tables=[_table()])

    first = build_table_chunks(parsed)
    second = build_table_chunks(parsed)

    assert [item.parent_id for item in first[0]] == [item.parent_id for item in second[0]]
    assert [item.chunk_id for item in first[1]] == [item.chunk_id for item in second[1]]


def test_visual_chunks_keep_asset_reference_and_exclude_unverified_chart_values():
    chart = ChartBlock(
        chart_id="chart-1",
        section_id="financials",
        title="Revenue trend",
        caption="Revenue over five years",
        available_labels=["FY2025"],
        asset_path="assets/chart-1.png",
        asset_sha256="b" * 64,
        provenance=[_source(page=7, block_id="chart-1")],
        data_points=[
            ChartDataPoint(label="FY2025", value_original="999", verification_status="unverified")
        ],
        interpretation_status="unverified",
    )
    figure = FigureBlock(
        figure_id="figure-1",
        section_id="financials",
        caption="Delivery centre network",
        available_labels=["India", "Europe"],
        searchable_description="Map showing delivery centre regions",
        asset_path="assets/figure-1.png",
        asset_sha256="c" * 64,
        provenance=[_source(page=8, block_id="figure-1")],
        interpretation_status="unverified",
    )

    parents, children = build_visual_chunks(_document(charts=[chart], figures=[figure]))

    assert len(parents) == len(children) == 2
    chart_child = next(item for item in children if item.metadata["visual_id"] == "chart-1")
    figure_child = next(item for item in children if item.metadata["visual_id"] == "figure-1")
    assert "999" not in chart_child.embedding_text
    assert chart_child.metadata["interpretation_status"] == "unverified"
    assert chart_child.metadata["is_verified_interpretation"] is False
    assert chart_child.metadata["asset_path"] == "assets/chart-1.png"
    assert "Map showing delivery centre regions" in figure_child.embedding_text
    assert "India | Europe" in figure_child.embedding_text
    assert parents[1].structured_content["asset_sha256"] == "c" * 64


def test_verified_explicit_chart_labels_are_searchable_without_inference():
    chart = ChartBlock(
        chart_id="chart-2",
        title="Headcount",
        available_labels=["FY2025"],
        legend_labels=["Employees"],
        asset_path="assets/chart-2.png",
        asset_sha256="d" * 64,
        provenance=[_source(page=9, block_id="chart-2")],
        data_points=[
            ChartDataPoint(
                label="FY2025", value_original="323,578", verification_status="explicit_label"
            )
        ],
        interpretation_status="verified_labels",
    )

    _, children = build_visual_chunks(_document(charts=[chart]))

    assert "Employees FY2025 323,578" in children[0].embedding_text
    assert children[0].metadata["is_verified_interpretation"] is True

