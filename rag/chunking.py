"""Content-aware chunk creation with parent and provenance retention."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from rag.models import ContentBlock, Report


@dataclass(frozen=True)
class ChildChunk:
    chunk_id: str
    parent_id: str
    text: str
    metadata: dict[str, Any]


def serialize_content(value: Any) -> str:
    """Turn extracted structured content into searchable, readable text."""
    if isinstance(value, str):
        return value.strip()
    if value is None:
        return ""
    if isinstance(value, dict):
        return "\n".join(
            f"{key}: {serialize_content(item)}"
            for key, item in value.items()
            if item is not None
        )
    if isinstance(value, list):
        return "\n".join(
            f"- {serialize_content(item)}" for item in value if item is not None
        )
    return str(value)


def serialize_table(block: ContentBlock) -> str:
    """Serialize common row-oriented table shapes; preserve unknown shapes."""
    content = block.content
    title = block.title or ""
    if not isinstance(content, dict):
        body = serialize_content(content)
        return f"Table: {title}\n{body}".strip()

    headers = content.get("headers", content.get("columns"))
    rows = content.get("rows", content.get("data"))
    if isinstance(headers, list) and isinstance(rows, list):
        heading = " | ".join(serialize_content(cell) for cell in headers)
        lines = [f"Table: {title}".strip(), heading]
        lines.extend(
            " | ".join(serialize_content(cell) for cell in row)
            if isinstance(row, (list, tuple))
            else serialize_content(row)
            for row in rows
        )
        return "\n".join(line for line in lines if line)

    return f"Table: {title}\n{serialize_content(content)}".strip()


def build_chunks(
    report: Report,
    *,
    chunk_size: int = 900,
    chunk_overlap: int = 120,
) -> tuple[dict[str, dict[str, Any]], list[ChildChunk]]:
    if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and overlap smaller than size")

    metadata = report.document_metadata
    company_code = canonical_company(metadata.company, metadata.company_full_name)
    parent_store: dict[str, dict[str, Any]] = {}
    chunks: list[ChildChunk] = []

    for page in report.pages:
        for block in page.content_blocks:
            body = (
                serialize_table(block)
                if block.content_type == "table"
                else serialize_content(block.content)
            )
            if block.title and block.content_type != "table":
                body = f"{block.title}\n{body}".strip()
            if not body:
                continue

            prefix = "\n".join(
                value
                for value in (
                    metadata.company_full_name or metadata.company,
                    metadata.report_title,
                    f"Fiscal year: {metadata.fiscal_year}",
                    f"Section: {page.section}" if page.section else None,
                    f"Subsection: {page.subsection}" if page.subsection else None,
                )
                if value
            )
            rendered = f"{prefix}\n{body}" if prefix else body
            parent_id = f"{metadata.report_id}:{block.block_id}"
            parent_json = block.model_dump(mode="json")
            parent_store[parent_id] = {
                "report_id": metadata.report_id,
                "company_code": company_code,
                "document_metadata": metadata.model_dump(mode="json"),
                "page": page.model_dump(mode="json", exclude={"content_blocks"}),
                "block": parent_json,
                "text": rendered,
            }
            child_texts = _table_chunks(body, chunk_size, chunk_overlap) \
                if block.content_type == "table" \
                else _split_text(body, chunk_size, chunk_overlap)
            for index, text in enumerate(child_texts):
                if not text.strip():
                    continue
                chunks.append(
                    ChildChunk(
                        chunk_id=f"{parent_id}#{index}",
                        parent_id=parent_id,
                        text=f"{prefix}\n{text}" if prefix else text,
                        metadata=_chunk_metadata(
                            metadata.model_dump(mode="json"),
                            page.model_dump(mode="json", exclude={"content_blocks"}),
                            parent_json,
                            company_code,
                        ),
                    )
                )
    return parent_store, chunks


def canonical_company(company: str, full_name: str | None = None) -> str:
    value = f"{company} {full_name or ''}".casefold()
    if "tata consultancy" in value or re.search(r"\btcs\b", value):
        return "TCS"
    if "infosys" in value:
        return "INFOSYS"
    if "hcl" in value:
        return "HCL"
    return re.sub(r"[^A-Z0-9]+", "_", company.upper()).strip("_")


def _chunk_metadata(
    document: dict[str, Any],
    page: dict[str, Any],
    block: dict[str, Any],
    company_code: str,
) -> dict[str, Any]:
    relationships = block.get("relationships") or {}
    source = block.get("source")
    evidence_text = source.get("evidence_text") if isinstance(source, dict) else None
    result: dict[str, Any] = {
        "report_id": str(document["report_id"]),
        "company": str(document["company"]),
        "company_code": company_code,
        "fiscal_year": str(document["fiscal_year"]),
        "report_title": str(document.get("report_title") or document["report_id"]),
        "reporting_period": str(document.get("reporting_period") or ""),
        "currency": str(document.get("currency") or ""),
        "report_type": str(document.get("report_type") or ""),
        "source_file": str(document.get("source_file") or ""),
        "pdf_page": int(page["pdf_page"]),
        "printed_page": str(page.get("printed_page") or ""),
        "section": str(page.get("section") or ""),
        "subsection": str(page.get("subsection") or ""),
        "content_type": str(block["content_type"]),
        "block_id": str(block["block_id"]),
        "block_title": str(block.get("title") or ""),
        "parent_id": str(relationships.get("parent_block_id") or ""),
        "related_block_ids": json.dumps(relationships.get("related_block_ids") or []),
        "logical_group_id": str(relationships.get("logical_group_id") or ""),
        "source_evidence_text": str(evidence_text or ""),
    }
    return result


def _split_text(text: str, size: int, overlap: int) -> list[str]:
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError:
        return _fallback_split(text, size, overlap)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_text(text)


def _table_chunks(text: str, size: int, overlap: int) -> list[str]:
    lines = text.splitlines()
    if len(lines) <= 2 or len(text) <= size:
        return [text]
    title = lines[0]
    header = lines[1]
    chunks: list[str] = []
    current: list[str] = [title, header]
    current_length = len(title) + len(header) + 2
    for row in lines[2:]:
        if current_length + len(row) + 1 > size and len(current) > 2:
            chunks.append("\n".join(current))
            carry: list[str] = []
            carry_length = 0
            if overlap:
                for previous_row in reversed(current[2:]):
                    if carry_length + len(previous_row) > overlap:
                        break
                    carry.insert(0, previous_row)
                    carry_length += len(previous_row) + 1
            current = [title, header, *carry]
            current_length = sum(len(part) + 1 for part in current)
        current.append(row)
        current_length += len(row) + 1
    if len(current) > 2:
        chunks.append("\n".join(current))
    return chunks or _split_text(text, size, overlap)


def _fallback_split(text: str, size: int, overlap: int) -> list[str]:
    if len(text) <= size:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if boundary > start:
                end = boundary
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return [chunk for chunk in chunks if chunk]
