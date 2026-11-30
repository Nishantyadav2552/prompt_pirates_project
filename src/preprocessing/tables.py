"""Version-tolerant conversion of exported Docling tables to shared schemas."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import re
from typing import Any

from src.schemas import (
    BoundingBox,
    ParsedTable,
    Provenance,
    ReportingScope,
    TableCell,
    TableColumn,
    TableRow,
)

from .models import DoclingParseResult, stable_id


PERIOD_RE = re.compile(r"(?:FY\s*)?20\d{2}(?:\s*[-/]\s*\d{2,4})?", re.IGNORECASE)


def process_tables(result: DoclingParseResult) -> tuple[list[ParsedTable], list[str]]:
    """Consume an existing Docling result; this function never reconverts."""

    if not result.success:
        return [], [f"Docling table extraction unavailable: {result.error or 'unknown error'}"]
    exported = result.exported or {}
    raw_tables = exported.get("tables", []) if isinstance(exported, Mapping) else []
    if not isinstance(raw_tables, Sequence) or isinstance(raw_tables, (str, bytes)):
        return [], ["Docling export contains a non-list tables field"]

    parsed: list[ParsedTable] = []
    warnings: list[str] = []
    for position, raw in enumerate(raw_tables):
        if not isinstance(raw, Mapping):
            warnings.append(f"table {position} was skipped because it is not an object")
            continue
        try:
            table, table_warnings = _parse_table(result.document_id, raw, position)
            warnings.extend(table_warnings)
            if table is not None:
                parsed.append(table)
        except Exception as exc:
            warnings.append(f"table {position} could not be mapped: {type(exc).__name__}: {exc}")
    return parsed, warnings


def _parse_table(
    document_id: str,
    raw: Mapping[str, Any],
    position: int,
) -> tuple[ParsedTable | None, list[str]]:
    warnings: list[str] = []
    data = raw.get("data") if isinstance(raw.get("data"), Mapping) else raw
    provenance = _provenance(document_id, raw, position)
    table_id = str(raw.get("table_id") or raw.get("id") or stable_id("table", document_id, position))
    title = _text(raw.get("title"))
    caption = _caption(raw)
    context = " ".join(part for part in (title, caption) if part)
    footnotes = _text_list(raw.get("footnotes"))

    if isinstance(data, Mapping) and isinstance(data.get("table_cells"), Sequence):
        columns, rows, grid_warnings = _from_docling_cells(
            document_id, table_id, data.get("table_cells", []), provenance
        )
    else:
        columns, rows, grid_warnings = _from_rows(document_id, table_id, data, provenance)
    warnings.extend(grid_warnings)

    if not columns or not rows:
        warnings.append(f"{table_id} has no usable grid and was retained only as a warning")
        return None, warnings

    header_text = " ".join(value for col in columns for value in col.header_path if value)
    all_text = " ".join([context, header_text, *footnotes])
    currency, unit, scale = _dimensions(all_text)
    periods = _unique(PERIOD_RE.findall(all_text))
    scope = _scope(all_text)
    section_id = raw.get("section_id")
    if section_id is not None:
        section_id = str(section_id)

    # Table-level dimensions are inherited only when explicitly visible in
    # caption/title/header/footnote text.  Missing dimensions remain None.
    columns = [
        column.model_copy(
            update={
                "financial_period": column.financial_period
                or _first_period(" ".join(column.header_path)),
                "currency": column.currency or currency,
                "unit": column.unit or unit,
                "scale": column.scale or scale,
            }
        )
        for column in columns
    ]
    verification = "verified_structure" if all(any(col.header_path) for col in columns) else "unverified"
    if verification == "unverified":
        warnings.append(f"{table_id} has one or more unlabeled columns")

    return ParsedTable(
        table_id=table_id,
        section_id=section_id,
        title=title,
        caption=caption,
        columns=columns,
        rows=rows,
        currency=currency,
        unit=unit,
        scale=scale,
        reporting_scope=scope,
        financial_periods=periods,
        footnotes=footnotes,
        continuation_of=_text(raw.get("continuation_of")),
        extraction_method="docling",
        verification_status=verification,
        provenance=provenance,
        warnings=warnings,
    ), warnings


def _from_docling_cells(
    document_id: str,
    table_id: str,
    raw_cells: Sequence[Any],
    table_provenance: list[Provenance],
) -> tuple[list[TableColumn], list[TableRow], list[str]]:
    warnings: list[str] = []
    cells: list[dict[str, Any]] = []
    for raw in raw_cells:
        if not isinstance(raw, Mapping):
            continue
        row = _integer(raw, "start_row_offset_idx", "row_index", default=0)
        col = _integer(raw, "start_col_offset_idx", "column_index", "col_index", default=0)
        end_row = _integer(raw, "end_row_offset_idx", default=row + 1)
        end_col = _integer(raw, "end_col_offset_idx", default=col + 1)
        cells.append(
            {
                "row": row,
                "col": col,
                "row_span": max(1, end_row - row),
                "col_span": max(1, end_col - col),
                "text": _text(raw.get("text")) or "",
                "column_header": bool(raw.get("column_header") or raw.get("is_column_header")),
                "row_header": bool(raw.get("row_header") or raw.get("is_row_header")),
                "prov": _cell_provenance(document_id, table_id, raw, row, col, table_provenance),
            }
        )
    if not cells:
        return [], [], [f"{table_id} contains no table cells"]

    column_count = max(cell["col"] + cell["col_span"] for cell in cells)
    header_rows = {cell["row"] for cell in cells if cell["column_header"]}
    columns: list[TableColumn] = []
    for col in range(column_count):
        header_path = _unique(
            cell["text"]
            for cell in sorted(cells, key=lambda item: (item["row"], item["col"]))
            if cell["column_header"]
            and cell["col"] <= col < cell["col"] + cell["col_span"]
            and cell["text"]
        )
        if not header_path:
            warnings.append(f"{table_id} column {col} has no explicit header")
            header_path = [""]
        columns.append(
            TableColumn(
                column_index=col,
                header_path=header_path,
                financial_period=_first_period(" ".join(header_path)),
            )
        )

    body_row_numbers = sorted({cell["row"] for cell in cells} - header_rows)
    rows: list[TableRow] = []
    for output_row, source_row in enumerate(body_row_numbers):
        source_cells = [cell for cell in cells if cell["row"] == source_row]
        label_path = [cell["text"] for cell in source_cells if cell["row_header"] and cell["text"]]
        mapped = [
            TableCell(
                row_index=output_row,
                column_index=cell["col"],
                value_original=cell["text"],
                row_span=cell["row_span"],
                column_span=cell["col_span"],
                provenance=cell["prov"],
            )
            for cell in sorted(source_cells, key=lambda item: item["col"])
        ]
        if mapped:
            rows.append(TableRow(row_index=output_row, label_path=label_path, cells=mapped))
    return columns, rows, warnings


def _from_rows(
    document_id: str,
    table_id: str,
    data: Mapping[str, Any],
    provenance: list[Provenance],
) -> tuple[list[TableColumn], list[TableRow], list[str]]:
    warnings: list[str] = []
    raw_columns = data.get("columns", [])
    raw_rows = data.get("rows", [])
    if not isinstance(raw_columns, Sequence) or isinstance(raw_columns, (str, bytes)):
        raw_columns = []
    if not isinstance(raw_rows, Sequence) or isinstance(raw_rows, (str, bytes)):
        raw_rows = []

    columns: list[TableColumn] = []
    for index, raw_col in enumerate(raw_columns):
        if isinstance(raw_col, Mapping):
            header = raw_col.get("header_path") or raw_col.get("headers") or raw_col.get("label")
            header_path = _text_list(header)
            period = _text(raw_col.get("financial_period")) or _first_period(" ".join(header_path))
            columns.append(
                TableColumn(
                    column_index=index,
                    header_path=header_path or [""],
                    financial_period=period,
                    currency=_text(raw_col.get("currency")),
                    unit=_text(raw_col.get("unit")),
                    scale=_text(raw_col.get("scale")),
                )
            )
        else:
            columns.append(TableColumn(column_index=index, header_path=[_text(raw_col) or ""]))
    if not columns and raw_rows:
        first = raw_rows[0]
        width = len(first.get("cells", [])) if isinstance(first, Mapping) else len(first)
        columns = [TableColumn(column_index=index, header_path=[""]) for index in range(width)]
        warnings.append(f"{table_id} did not expose column headers")

    rows: list[TableRow] = []
    for row_index, raw_row in enumerate(raw_rows):
        values = raw_row.get("cells", []) if isinstance(raw_row, Mapping) else raw_row
        labels = _text_list(raw_row.get("label_path")) if isinstance(raw_row, Mapping) else []
        if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
            continue
        mapped: list[TableCell] = []
        for column_index, raw_cell in enumerate(values):
            if isinstance(raw_cell, Mapping):
                value = _text(raw_cell.get("value_original") or raw_cell.get("text")) or ""
                row_span = _integer(raw_cell, "row_span", default=1)
                column_span = _integer(raw_cell, "column_span", "col_span", default=1)
                cell_prov = _cell_provenance(
                    document_id, table_id, raw_cell, row_index, column_index, provenance
                )
            else:
                value = _text(raw_cell) or ""
                row_span = column_span = 1
                cell_prov = [
                    source.model_copy(
                        update={
                            "table_id": table_id,
                            "row_indices": [row_index],
                            "column_indices": [column_index],
                            "source_excerpt": value,
                        }
                    )
                    for source in provenance
                ]
            mapped.append(
                TableCell(
                    row_index=row_index,
                    column_index=column_index,
                    value_original=value,
                    row_span=max(1, row_span),
                    column_span=max(1, column_span),
                    provenance=cell_prov,
                )
            )
        if mapped:
            rows.append(TableRow(row_index=row_index, label_path=labels, cells=mapped))
    return columns, rows, warnings


def _provenance(document_id: str, raw: Mapping[str, Any], position: int) -> list[Provenance]:
    raw_prov = raw.get("prov") or raw.get("provenance") or []
    if isinstance(raw_prov, Mapping):
        raw_prov = [raw_prov]
    output: list[Provenance] = []
    for item in raw_prov if isinstance(raw_prov, Sequence) else []:
        if not isinstance(item, Mapping):
            continue
        page = _integer(item, "page_no", "page", "pdf_page", default=1)
        bbox = _bbox(item.get("bbox"))
        output.append(
            Provenance(
                document_id=document_id,
                pdf_page=max(1, page),
                printed_page=_text(item.get("printed_page")),
                bbox=bbox,
                source_excerpt=_text(raw.get("text")) or _caption(raw),
            )
        )
    if not output:
        output.append(Provenance(document_id=document_id, pdf_page=1))
    return output


def _cell_provenance(
    document_id: str,
    table_id: str,
    raw: Mapping[str, Any],
    row: int,
    col: int,
    fallback: list[Provenance],
) -> list[Provenance]:
    own = _provenance(document_id, raw, 0) if raw.get("prov") or raw.get("provenance") else fallback
    text = _text(raw.get("text") or raw.get("value_original"))
    return [
        source.model_copy(
            update={
                "table_id": table_id,
                "row_indices": [row],
                "column_indices": [col],
                "source_excerpt": text,
            }
        )
        for source in own
    ]


def _bbox(raw: Any) -> BoundingBox | None:
    if isinstance(raw, Mapping):
        values = (
            raw.get("x0", raw.get("l")),
            raw.get("y0", raw.get("t")),
            raw.get("x1", raw.get("r")),
            raw.get("y1", raw.get("b")),
        )
    elif isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)) and len(raw) >= 4:
        values = raw[:4]
    else:
        return None
    if any(value is None for value in values):
        return None
    x0, x1 = sorted((float(values[0]), float(values[2])))
    y0, y1 = sorted((float(values[1]), float(values[3])))
    if x1 <= x0 or y1 <= y0:
        return None
    return BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)


def _caption(raw: Mapping[str, Any]) -> str | None:
    direct = _text(raw.get("caption"))
    if direct:
        return direct
    captions = _text_list(raw.get("captions"))
    return " ".join(captions) or None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, Mapping):
        for key in ("text", "value", "label", "name"):
            if key in value:
                return _text(value[key])
        return None
    text = str(value).strip()
    return text or None


def _text_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [text for item in value if (text := _text(item))]
    text = _text(value)
    return [text] if text else []


def _integer(raw: Mapping[str, Any], *keys: str, default: int) -> int:
    for key in keys:
        if key in raw and raw[key] is not None:
            try:
                return int(raw[key])
            except (TypeError, ValueError):
                pass
    return default


def _first_period(text: str) -> str | None:
    match = PERIOD_RE.search(text)
    return match.group(0) if match else None


def _unique(values: Any) -> list[str]:
    output: list[str] = []
    for value in values:
        if value and value not in output:
            output.append(value)
    return output


def _scope(text: str) -> ReportingScope:
    lowered = text.lower()
    if "consolidated" in lowered:
        return ReportingScope.CONSOLIDATED
    if "standalone" in lowered:
        return ReportingScope.STANDALONE
    if "segment" in lowered:
        return ReportingScope.SEGMENT
    return ReportingScope.UNKNOWN


def _dimensions(text: str) -> tuple[str | None, str | None, str | None]:
    lowered = text.lower()
    currency = None
    if "₹" in text or "inr" in lowered or "rs." in lowered or "rupee" in lowered:
        currency = "INR"
    elif "us$" in lowered or "usd" in lowered:
        currency = "USD"

    scale = None
    for candidate in ("crore", "million", "billion", "thousand", "lakh"):
        if candidate in lowered:
            scale = candidate
            break
    unit = "%" if "%" in text or "percent" in lowered else scale
    return currency, unit, scale
