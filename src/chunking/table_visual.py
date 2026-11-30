"""Table-aware and visual chunk construction from preprocessing output.

This module deliberately consumes :class:`ParsedDocument`; it never opens the
source PDF.  Structured values remain verbatim so indexing cannot accidentally
become a second metric-extraction step.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from src.schemas import Chunk, ParentChunk, ParsedDocument, Provenance

from .config import ChunkingConfig, stable_chunk_id


def _section_title(document: ParsedDocument, section_id: str | None) -> str | None:
    section = next((item for item in document.sections if item.section_id == section_id), None)
    return section.title if section else None


def _pages(provenance: Sequence[Provenance]) -> tuple[int, int]:
    pages = [item.pdf_page for item in provenance]
    return min(pages), max(pages)


def _unique_provenance(items: Iterable[Provenance]) -> list[Provenance]:
    unique: dict[str, Provenance] = {}
    for item in items:
        key = item.model_dump_json(exclude_none=False)
        unique.setdefault(key, item)
    return list(unique.values())


def _render_headers(table) -> list[str]:
    return [" > ".join(column.header_path) for column in table.columns]


def _render_table_context(table) -> list[str]:
    lines: list[str] = []
    if table.title:
        lines.append(f"Table: {table.title}")
    if table.caption:
        lines.append(f"Caption: {table.caption}")
    lines.append(f"Scope: {table.reporting_scope.value}")
    descriptors = [
        ("Currency", table.currency),
        ("Unit", table.unit),
        ("Scale", table.scale),
        ("Financial periods", ", ".join(table.financial_periods) or None),
    ]
    lines.extend(f"{label}: {value}" for label, value in descriptors if value)
    lines.append("Columns: " + " | ".join(_render_headers(table)))
    return lines


def _render_rows(table, rows) -> str:
    headers = {column.column_index: " > ".join(column.header_path) for column in table.columns}
    lines = _render_table_context(table)
    for row in rows:
        label = " > ".join(row.label_path) or f"Row {row.row_index}"
        values = "; ".join(
            f"{headers[cell.column_index]}={cell.value_original}" for cell in row.cells
        )
        lines.append(f"{label}: {values}")
    if table.footnotes:
        lines.append("Footnotes: " + " | ".join(table.footnotes))
    return "\n".join(lines)


def build_table_chunks(
    document: ParsedDocument, config: ChunkingConfig | None = None
) -> tuple[list[ParentChunk], list[Chunk]]:
    """Create complete table parents and row-group children."""

    config = config or ChunkingConfig()
    parents: list[ParentChunk] = []
    children: list[Chunk] = []
    record = document.document

    for table in document.tables:
        parent_id = stable_chunk_id("parent-table", record.document_id, table.table_id)
        full_text = _render_rows(table, table.rows)
        parents.append(
            ParentChunk(
                parent_id=parent_id,
                document_id=record.document_id,
                parent_type="table",
                section_id=table.section_id,
                content=full_text,
                structured_content=table.model_dump(mode="json"),
                provenance=table.provenance,
            )
        )

        size = config.table_rows_per_child
        for offset in range(0, len(table.rows), size):
            rows = table.rows[offset : offset + size]
            row_indices = [row.row_index for row in rows]
            cells = [cell for row in rows for cell in row.cells]
            column_indices = sorted({cell.column_index for cell in cells})
            provenance = _unique_provenance(
                [source for cell in cells for source in cell.provenance] or table.provenance
            )
            page_start, page_end = _pages(provenance)
            content = _render_rows(table, rows)
            child_id = stable_chunk_id(
                "chunk-table", record.document_id, table.table_id, *row_indices
            )
            children.append(
                Chunk(
                    chunk_id=child_id,
                    document_id=record.document_id,
                    parent_id=parent_id,
                    company_id=record.company_id,
                    company_name=record.company_name,
                    report_year=record.report_year,
                    chunk_type="table",
                    section_id=table.section_id,
                    section=_section_title(document, table.section_id),
                    content=content,
                    embedding_text=content,
                    page_start=page_start,
                    page_end=page_end,
                    table_id=table.table_id,
                    reporting_scope=table.reporting_scope,
                    provenance=provenance,
                    metadata={
                        "table_id": table.table_id,
                        "row_indices": ",".join(map(str, row_indices)),
                        "column_indices": ",".join(map(str, column_indices)),
                        "column_headers": " | ".join(_render_headers(table)),
                        "financial_periods": " | ".join(table.financial_periods),
                        "currency": table.currency,
                        "unit": table.unit,
                        "scale": table.scale,
                        "reporting_scope": table.reporting_scope.value,
                        "verification_status": table.verification_status,
                    },
                )
            )
    return parents, children


def _visual_text(visual, kind: str) -> str:
    lines: list[str] = []
    title = visual.title or visual.caption
    if title:
        lines.append(f"{kind.title()}: {title}")
    if visual.caption and visual.caption != title:
        lines.append(f"Caption: {visual.caption}")

    if kind == "chart":
        # Labels and values enter search only when preprocessing explicitly
        # verified them.  No values are estimated from pixels here.
        if visual.interpretation_status == "verified_labels":
            labels = [*visual.available_labels, *visual.legend_labels]
            if visual.x_axis_label:
                labels.append(visual.x_axis_label)
            if visual.y_axis_label:
                labels.append(visual.y_axis_label)
            if labels:
                lines.append("Labels: " + " | ".join(dict.fromkeys(labels)))
            points = [
                point for point in visual.data_points if point.verification_status == "explicit_label"
            ]
            if points:
                rendered = [
                    " ".join(
                        part
                        for part in (
                            point.series
                            or (visual.legend_labels[0] if len(visual.legend_labels) == 1 else None),
                            point.label,
                            point.value_original,
                        )
                        if part
                    )
                    for point in points
                ]
                lines.append("Explicit data labels: " + " | ".join(rendered))
        if visual.unit:
            lines.append(f"Unit: {visual.unit}")
    else:
        if visual.searchable_description:
            lines.append(f"Description: {visual.searchable_description}")
        if visual.associated_text:
            lines.append(f"Context: {visual.associated_text}")
        if visual.available_labels:
            lines.append("Visible labels: " + " | ".join(visual.available_labels))
    return "\n".join(lines)


def build_visual_chunks(document: ParsedDocument) -> tuple[list[ParentChunk], list[Chunk]]:
    """Make searchable records for existing visual metadata and evidence."""

    parents: list[ParentChunk] = []
    children: list[Chunk] = []
    record = document.document
    visuals = [("chart", item.chart_id, item) for item in document.charts]
    visuals.extend(("figure", item.figure_id, item) for item in document.figures)

    for kind, visual_id, visual in visuals:
        content = _visual_text(visual, kind).strip()
        if not content:
            continue
        parent_id = stable_chunk_id("parent-visual", record.document_id, visual_id)
        child_id = stable_chunk_id("chunk-visual", record.document_id, visual_id)
        status = visual.interpretation_status
        parent = ParentChunk(
            parent_id=parent_id,
            document_id=record.document_id,
            parent_type="visual",
            section_id=visual.section_id,
            content=content,
            structured_content={
                "visual_type": kind,
                "visual_id": visual_id,
                "asset_path": visual.asset_path,
                "asset_sha256": visual.asset_sha256,
                "interpretation_status": status,
            },
            provenance=visual.provenance,
        )
        page_start, page_end = _pages(visual.provenance)
        child = Chunk(
            chunk_id=child_id,
            document_id=record.document_id,
            parent_id=parent_id,
            company_id=record.company_id,
            company_name=record.company_name,
            report_year=record.report_year,
            chunk_type="visual",
            section_id=visual.section_id,
            section=_section_title(document, visual.section_id),
            content=content,
            embedding_text=content,
            page_start=page_start,
            page_end=page_end,
            provenance=visual.provenance,
            metadata={
                "visual_type": kind,
                "visual_id": visual_id,
                "asset_path": visual.asset_path,
                "asset_sha256": visual.asset_sha256,
                "interpretation_status": status,
                "is_verified_interpretation": status == "verified_labels",
            },
        )
        parents.append(parent)
        children.append(child)
    return parents, children

