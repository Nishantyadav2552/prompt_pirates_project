"""Parsed text, table, KPI, visual, and document contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from .common import Identifier, Provenance, ReportingScope, StrictModel
from .document import DocumentRecord, Section


class ExtractionMethod(StrEnum):
    DOCLING = "docling"
    PYMUPDF = "pymupdf"
    OCR = "ocr"
    COMBINED = "combined"


class TextBlock(StrictModel):
    block_id: Identifier
    block_type: Literal["heading", "paragraph", "list"]
    section_id: Identifier | None = None
    reading_order: int = Field(ge=0)
    original_text: str = Field(min_length=1)
    cleaned_text: str = Field(min_length=1)
    extraction_method: ExtractionMethod
    provenance: list[Provenance] = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)


class TableColumn(StrictModel):
    column_index: int = Field(ge=0)
    header_path: list[str] = Field(min_length=1)
    financial_period: str | None = None
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None


class TableCell(StrictModel):
    row_index: int = Field(ge=0)
    column_index: int = Field(ge=0)
    value_original: str
    value_normalized: str | None = None
    row_span: int = Field(default=1, ge=1)
    column_span: int = Field(default=1, ge=1)
    provenance: list[Provenance] = Field(min_length=1)


class TableRow(StrictModel):
    row_index: int = Field(ge=0)
    label_path: list[str] = Field(default_factory=list)
    cells: list[TableCell]

    @model_validator(mode="after")
    def validate_cell_rows(self) -> "TableRow":
        if any(cell.row_index != self.row_index for cell in self.cells):
            raise ValueError("table cell row_index must match its containing row")
        return self


class ParsedTable(StrictModel):
    table_id: Identifier
    section_id: Identifier | None = None
    title: str | None = None
    caption: str | None = None
    columns: list[TableColumn] = Field(min_length=1)
    rows: list[TableRow] = Field(min_length=1)
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    reporting_scope: ReportingScope
    financial_periods: list[str] = Field(default_factory=list)
    footnotes: list[str] = Field(default_factory=list)
    continuation_of: Identifier | None = None
    extraction_method: str = Field(min_length=1)
    verification_status: Literal["verified_structure", "unverified"]
    provenance: list[Provenance] = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_grid(self) -> "ParsedTable":
        column_indices = {column.column_index for column in self.columns}
        if len(column_indices) != len(self.columns):
            raise ValueError("table column indices must be unique")
        if any(cell.column_index not in column_indices for row in self.rows for cell in row.cells):
            raise ValueError("table cell references an undefined column")
        return self


class KPIBlock(StrictModel):
    kpi_id: Identifier
    section_id: Identifier | None = None
    original_label: str = Field(min_length=1)
    raw_value: str
    currency: str | None = None
    unit: str | None = None
    scale: str | None = None
    reporting_period: str | None = None
    context: str | None = None
    extraction_method: str = Field(min_length=1)
    verification_status: Literal["candidate", "verified", "rejected"] = "candidate"
    provenance: list[Provenance] = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)


class ChartDataPoint(StrictModel):
    label: str = Field(min_length=1)
    value_original: str
    series: str | None = None
    verification_status: Literal["explicit_label", "unverified"]


class VisualBlockBase(StrictModel):
    section_id: Identifier | None = None
    title: str | None = None
    caption: str | None = None
    available_labels: list[str] = Field(default_factory=list)
    asset_path: str = Field(min_length=1)
    asset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provenance: list[Provenance] = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)


class ChartBlock(VisualBlockBase):
    chart_id: Identifier
    chart_type: str | None = None
    x_axis_label: str | None = None
    y_axis_label: str | None = None
    legend_labels: list[str] = Field(default_factory=list)
    data_points: list[ChartDataPoint] = Field(default_factory=list)
    unit: str | None = None
    interpretation_status: Literal["metadata_only", "verified_labels", "unverified"]


class FigureBlock(VisualBlockBase):
    figure_id: Identifier
    figure_type: str | None = None
    associated_text: str | None = None
    searchable_description: str | None = None
    interpretation_status: Literal["metadata_only", "unverified"]


class FallbackBlock(StrictModel):
    block_id: Identifier
    attempted_type: str | None = None
    raw_text: str | None = None
    asset_path: str | None = None
    extraction_method: str = Field(min_length=1)
    provenance: list[Provenance] = Field(min_length=1)
    warnings: list[str] = Field(min_length=1)


class ExtractionWarning(StrictModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    severity: Literal["info", "warning", "error"]
    pdf_page: int | None = Field(default=None, ge=1)
    block_id: Identifier | None = None


class ExtractionSummary(StrictModel):
    status: Literal["complete", "complete_with_warnings", "failed"]
    page_count: int = Field(gt=0)
    empty_pages: list[int] = Field(default_factory=list)
    scanned_pages: list[int] = Field(default_factory=list)
    fallback_pages: list[int] = Field(default_factory=list)
    block_counts: dict[str, int] = Field(default_factory=dict)


class ParsedDocument(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    document: DocumentRecord
    sections: list[Section] = Field(default_factory=list)
    text_blocks: list[TextBlock] = Field(default_factory=list)
    tables: list[ParsedTable] = Field(default_factory=list)
    kpis: list[KPIBlock] = Field(default_factory=list)
    charts: list[ChartBlock] = Field(default_factory=list)
    figures: list[FigureBlock] = Field(default_factory=list)
    fallback_blocks: list[FallbackBlock] = Field(default_factory=list)
    extraction_summary: ExtractionSummary
    warnings: list[ExtractionWarning] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_cross_references(self) -> "ParsedDocument":
        document_id = self.document.document_id
        section_ids = {section.section_id for section in self.sections}
        if len(section_ids) != len(self.sections):
            raise ValueError("section IDs must be unique")
        for section in self.sections:
            if section.parent_section_id and section.parent_section_id not in section_ids:
                raise ValueError("section references an unknown parent section")

        content = [*self.text_blocks, *self.tables, *self.kpis, *self.charts, *self.figures, *self.fallback_blocks]
        identifiers = [
            getattr(item, "block_id", None)
            or getattr(item, "table_id", None)
            or getattr(item, "kpi_id", None)
            or getattr(item, "chart_id", None)
            or getattr(item, "figure_id", None)
            for item in content
        ]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("content IDs must be unique within a document")
        for item in content:
            section_id = getattr(item, "section_id", None)
            if section_id and section_id not in section_ids:
                raise ValueError("content references an unknown section")
            if any(source.document_id != document_id for source in item.provenance):
                raise ValueError("content provenance must reference the containing document")
            if any(source.pdf_page > self.document.page_count for source in item.provenance):
                raise ValueError("content provenance page exceeds document page count")
        if self.extraction_summary.page_count != self.document.page_count:
            raise ValueError("extraction page count must match document page count")
        return self


# Compatibility name for architecture notes; do not create a second wire format.
ProcessedDocument = ParsedDocument
